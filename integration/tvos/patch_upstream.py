#!/usr/bin/env python3
"""Apply narrow, auditable AI TV changes to a pinned Apache-2.0 tvOS-Launcher clone.

This preserves the upstream Java UI, layouts, motion system, app switching, weather,
JustWatch poster search, Nuvio integration, and attribution. Fail on drift.
"""
from pathlib import Path

root = Path("upstream")
assert (root / "LICENSE").exists(), "Missing upstream LICENSE"
assert (root / "NOTICE").exists(), "Missing upstream NOTICE"

# Keep the installed AI TV application ID and generated resource package.
for file in [root / "AndroidManifest.xml", *root.glob("src/**/*.java")]:
    data = file.read_text(encoding="utf-8")
    if "com.techgenius.tvoslauncher" in data:
        file.write_text(data.replace("com.techgenius.tvoslauncher", "com.techpp.glass"), encoding="utf-8")
source = root / "src/com/techgenius/tvoslauncher"
dest = root / "src/com/techpp/glass"
dest.parent.mkdir(parents=True, exist_ok=True)
source.rename(dest)
# Native adaptation of the cloned MIT-licensed Recommenders TF-IDF model.
import shutil
shutil.copy2("app/src/main/java/com/techpp/glass/ContentRecommender.java", dest / "ContentRecommender.java")
shutil.copy2("integration/tvos/AiCatalog.java", dest / "AiCatalog.java")
shutil.copy2("integration/tvos/RegionalCatalog.java", dest / "RegionalCatalog.java")
shutil.copy2("integration/tvos/TvMediaPolicy.java", dest / "TvMediaPolicy.java")
shutil.copy2("integration/tvos/assets/regional_catalogs.json.gz", root / "assets/regional_catalogs.json.gz")
for kind in ["movie","series"]:
    shutil.copy2(f"integration/tvos/assets/global_{kind}.json.gz",root / f"assets/global_{kind}.json.gz")
shutil.copy2("vendor/recommenders/LICENSE", root / "assets/RECOMMENDERS-LICENSE.txt")
shutil.copy2("vendor/shadcn-ui/LICENSE.md", root / "assets/SHADCN-LICENSE.txt")

manifest = root / "AndroidManifest.xml"
content = manifest.read_text()
assert 'android:label="tvOS Launcher"' in content
content = content.replace('android:label="tvOS Launcher"', 'android:label="AI TV · Glass"')
content=content.replace("<queries>",'<queries>\n        <package android:name="com.nuvio.tv" />',1)
manifest.write_text(content)

# Upstream's real updater must never suggest its differently signed APK.
updater = dest / "AppUpdater.java"
content = updater.read_text()
assert "https://api.github.com/repos/techgenius1/tvOS-Launcher/releases/latest" in content
content = content.replace("https://api.github.com/repos/techgenius1/tvOS-Launcher/releases/latest",
                          "https://api.github.com/repos/sriram-med/Ai_tv/releases/latest")
content = content.replace("https://github.com/techgenius1/tvOS-Launcher/releases/latest/download/tvos-home.apk",
                          "https://github.com/sriram-med/Ai_tv/releases/latest/download/ai-tv.apk")
# Preserve the AI TV release tag scheme (ai-tv-v1.8.0) in update comparisons.
# The unmodified upstream parser strips only leading 'v', producing a confusing label.
anchor_version = 'String s = v.trim();'
assert content.count(anchor_version) == 1
content = content.replace(anchor_version, 'String s = v.trim();\n        if (s.startsWith("ai-tv-")) s = s.substring("ai-tv-".length());')
assert 'techgenius1/tvOS-Launcher/releases/latest' not in content
assert 'ai-tv.apk' in content
updater.write_text(content)

main = dest / "MainActivity.java"
data = main.read_text()
anchor = "        searchButton.setOnClickListener(v -> showSearch(null));"
assert data.count(anchor) == 1, "Upstream changed Search button; manual review required"
# Additional visible control in the original upstream dock/header, not an invented home.
injection = r'''
        // AI TV integration: visible AI button in upstream tvOS search header.
        TextView aiTvButton = text(14, Ui.font(this, "semibold"), 1f);
        aiTvButton.setText("\u2726 AI");
        aiTvButton.setGravity(Gravity.CENTER);
        aiTvButton.setTextColor(Color.WHITE);
        aiTvButton.setFocusable(true);
        aiTvButton.setClickable(true);
        GradientDrawable aiTvGlass = new GradientDrawable();
        aiTvGlass.setColor(0xAA203A3D);
        aiTvGlass.setCornerRadius(dp(19));
        aiTvButton.setBackground(aiTvGlass);
        LinearLayout.LayoutParams aiTvButtonParams = new LinearLayout.LayoutParams(dp(66), btn);
        aiTvButtonParams.leftMargin = dp(10);
        clockBox.addView(aiTvButton, aiTvButtonParams);
        aiTvButton.setOnFocusChangeListener((v, focused) -> {
            v.animate().cancel();
            v.animate().scaleX(focused ? 1.10f : 1f).scaleY(focused ? 1.10f : 1f)
                .setDuration(175).setInterpolator(LIFT).start();
            aiTvButton.setTextColor(focused ? 0xFFB8FFF0 : Color.WHITE);
        });
        aiTvButton.setOnClickListener(v -> {
            showSearch(null);
            if (search != null) search.openAiChooser();
        });
        searchButton.setOnLongClickListener(v -> {
            showSearch(null);
            if (search != null) search.openAiChooser();
            return true;
        });
'''
data = data.replace(anchor, anchor + "\n" + injection)
main.write_text(data)

search = dest / "SearchPanel.java"
data = search.read_text()
assert data.startswith("package com.techpp.glass;")
data = data.replace("import android.content.Intent;",
                    "import android.content.Intent;\nimport android.app.AlertDialog;\nimport org.json.JSONArray;\nimport org.json.JSONObject;")
anchor = "    void fillTitles(List<Search.Title> ts) {"
assert data.count(anchor) == 1
helper = r'''
    private boolean aiMode, syncingAiInput;
    private android.widget.EditText aiSearchInput;
    private View aiFirstKey;
    private LinearLayout aiSearchChrome, aiKeyboard;
    private TextView regionButton, moodButton;
    private String selectedLanguage="", selectedMood="", selectedKind="";
    private int visiblePerRail=12;

    private void chooseRegion() {
        new AlertDialog.Builder(a).setTitle("Regional catalogue")
            .setSingleChoiceItems(RegionalCatalog.NAMES,RegionalCatalog.index(selectedLanguage),(dialog,which)->{
                selectedLanguage=RegionalCatalog.CODES[which];
                a.getSharedPreferences("ai_regions",0).edit().putString("language",selectedLanguage).apply();
                regionButton.setText(selectedLanguage.isEmpty()?"REGION":RegionalCatalog.name(selectedLanguage).toUpperCase(java.util.Locale.ROOT));
                aiKeyboard.setVisibility(View.GONE);dialog.dismiss();aiPick(q(),"");
            }).setNegativeButton("Close",null).show();
    }
    private void chooseMood() {
        String[] labels={"All moods","Feel good","Unwind","Adrenaline","Mind bending","Dark & tense","Family","Romantic"};
        String[] queries={"","comedy","documentary","action","science fiction","thriller","family","romance"};
        int selected=java.util.Arrays.asList(queries).indexOf(selectedMood);
        new AlertDialog.Builder(a).setTitle("How do you feel?")
            .setSingleChoiceItems(labels,Math.max(0,selected),(dialog,index)->{
                selectedMood=queries[index];visiblePerRail=12;
                moodButton.setText(index==0?"MOOD":labels[index].toUpperCase(java.util.Locale.ROOT));
                aiKeyboard.setVisibility(View.GONE);dialog.dismiss();aiPick(q(),selectedKind);
            }).setNegativeButton("Close",null).show();
    }
    private void openNuvio() {
        String nuvioPackage=NuvioCloud.installedApp(a);
        if(nuvioPackage==null)nuvioPackage=TvMediaPolicy.NUVIO_PACKAGE;
        Intent launch=a.getPackageManager().getLeanbackLaunchIntentForPackage(nuvioPackage);
        if(launch==null)launch=a.getPackageManager().getLaunchIntentForPackage(nuvioPackage);
        if(launch!=null){a.startActivity(launch);return;}
        new AlertDialog.Builder(a).setTitle("Nuvio TV is not installed")
            .setMessage("Install Nuvio TV to open recommended titles and use its configured library and add-ons.")
            .setPositiveButton("Official download",(dialog,which)->{
                try {a.startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://github.com/NuvioMedia/NuvioTV/releases/latest")));}
                catch(Exception unavailable){android.widget.Toast.makeText(a,"Open github.com/NuvioMedia/NuvioTV/releases on your phone to install Nuvio TV.",android.widget.Toast.LENGTH_LONG).show();}
            }).setNegativeButton("Close",null).show();
    }

    /** Persistent search tools live outside result rails so recommendations cannot hide them. */
    private void setupAiSearch() {
        aiMode = true;
        selectedLanguage=a.getSharedPreferences("ai_regions",0).getString("language","");
        if (aiSearchChrome != null) return;
        keyScroll.setVisibility(View.GONE);
        queryView.setText("AI DISCOVERY");
        queryView.setTextColor(0xFFB8FFF0);
        queryView.setAlpha(1f);
        LinearLayout col = (LinearLayout) keyScroll.getParent();
        // Focus-driven ScrollView scrolling must never draw recommendations into the toolbar.
        col.setClipChildren(true);
        results.setClipChildren(true);
        results.setClipToPadding(true);
        results.setPadding(0, a.dp(12), 0, a.dp(24));
        queryView.setEllipsize(TextUtils.TruncateAt.END);
        aiSearchChrome = new LinearLayout(a);
        aiSearchChrome.setOrientation(LinearLayout.VERTICAL);
        aiSearchChrome.setPadding(a.dockOuter, a.dp(8), a.dockOuter, a.dp(8));
        GradientDrawable surface = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{0xFA18181B, 0xF009090B});
        surface.setCornerRadius(a.dp(18));
        surface.setStroke(a.dp(1), 0xFF3F3F46);
        aiSearchChrome.setBackground(surface);
        LinearLayout.LayoutParams chromeParams=new LinearLayout.LayoutParams(-1,-2);
        chromeParams.topMargin=a.dp(10);
        chromeParams.bottomMargin=a.dp(12);
        col.addView(aiSearchChrome,1,chromeParams);
        LinearLayout bar = new LinearLayout(a);
        bar.setBaselineAligned(false);
        bar.setMinimumHeight(a.dp(44));
        bar.setGravity(Gravity.CENTER_VERTICAL);
        aiSearchInput = new android.widget.EditText(a);
        aiSearchInput.setId(View.generateViewId());
        aiSearchInput.setSingleLine(true);
        aiSearchInput.setTextColor(Color.WHITE);
        aiSearchInput.setHintTextColor(0xFFAAC1D1);
        aiSearchInput.setHint("Search movies, series or a mood...");
        aiSearchInput.setTextSize(16);
        aiSearchInput.setPadding(a.dp(12), a.dp(8), a.dp(12), a.dp(8));
        aiSearchInput.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH);
        aiSearchInput.setInputType(android.text.InputType.TYPE_CLASS_TEXT);
        GradientDrawable field = new GradientDrawable();
        field.setColor(0xFF09090B); field.setCornerRadius(a.dp(10));
        field.setStroke(a.dp(1), 0xFF5D8EAA); aiSearchInput.setBackground(field);
        bar.addView(aiSearchInput, new LinearLayout.LayoutParams(0, a.dp(44), 1f));
        bar.addView(chip("SEARCH", () -> submitAiSearch(false)));
        bar.addView(chip("RECOMMEND", () -> submitAiSearch(true)));
        aiSearchChrome.addView(bar);
        bar = new LinearLayout(a);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(0,a.dp(6),0,0);
        bar.addView(chip("KEYBOARD", () -> {
            aiKeyboard.setVisibility(aiKeyboard.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE);
            if(aiKeyboard.getVisibility()==View.VISIBLE && aiFirstKey!=null)aiFirstKey.requestFocus();
        }));
        regionButton=(TextView)chip(selectedLanguage.isEmpty()?"REGION":RegionalCatalog.name(selectedLanguage).toUpperCase(java.util.Locale.ROOT),this::chooseRegion);
        bar.addView(regionButton);
        moodButton=(TextView)chip("MOOD",this::chooseMood);
        bar.addView(moodButton);
        bar.addView(chip("NUVIO",this::openNuvio));
        aiSearchChrome.addView(bar);
        aiSearchInput.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
            public void onTextChanged(CharSequence s,int start,int before,int count) {
                if (!syncingAiInput) setQuery(s.toString());
            }
            public void afterTextChanged(android.text.Editable text) {}
        });
        aiSearchInput.setOnEditorActionListener((v, action, event) -> {
            if (action == android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH ||
                (event != null && event.getKeyCode() == KeyEvent.KEYCODE_ENTER &&
                 event.getAction() == KeyEvent.ACTION_UP)) {
                submitAiSearch(false); return true;
            }
            return false;
        });
        aiKeyboard = new LinearLayout(a);
        LinearLayout keyboard = aiKeyboard;
        keyboard.setVisibility(View.GONE);
        keyboard.setOrientation(LinearLayout.VERTICAL);
        keyboard.setGravity(Gravity.CENTER_HORIZONTAL);
        for (String letters : new String[]{"qwertyuiop", "asdfghjkl", "zxcvbnm"}) {
            LinearLayout row = new LinearLayout(a);
            row.setGravity(Gravity.CENTER);
            for (int i=0; i<letters.length(); i++) {
                final String letter = letters.substring(i,i+1);
                View k = key(letter, a.dp(40), () -> type(letter));
                if (aiFirstKey == null) aiFirstKey = k;
                row.addView(k);
            }
            keyboard.addView(row);
        }
        LinearLayout controls = new LinearLayout(a);
        controls.setGravity(Gravity.CENTER);
        controls.addView(key("SPACE", a.dp(96), () -> type(" ")));
        controls.addView(key("DELETE", a.dp(85), this::backspace));
        controls.addView(key("123 / !?", a.dp(92), () -> {
            aiSearchInput.requestFocus();
            android.view.inputmethod.InputMethodManager ime =
                (android.view.inputmethod.InputMethodManager) a.getSystemService(android.content.Context.INPUT_METHOD_SERVICE);
            if (ime != null) ime.showSoftInput(aiSearchInput, android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT);
        }));
        controls.addView(key("CLEAR", a.dp(75), this::clear));
        controls.addView(key("BROWSE", a.dp(85), this::openAiChooser));
        keyboard.addView(controls);
        aiSearchChrome.addView(keyboard);
    }

    private void submitAiSearch(boolean rank) {
        aiKeyboard.setVisibility(View.GONE);
        String prompt = aiSearchInput.getText().toString().trim();
        if (prompt.isEmpty()) { openAiChooser(); return; }
        android.view.inputmethod.InputMethodManager ime =
            (android.view.inputmethod.InputMethodManager) a.getSystemService(android.content.Context.INPUT_METHOD_SERVICE);
        if (ime != null) ime.hideSoftInputFromWindow(aiSearchInput.getWindowToken(), 0);
        if (rank || !selectedLanguage.isEmpty()) aiPick(prompt, "");
        else setQuery(prompt);
    }

    /** Recommendations open directly, without cloud-key or pairing dialogs. */
    void openAiChooser() {
        setupAiSearch();
        a.handler.removeCallbacks(fetch);
        Search.cancel();
        showCuratedPicks(q(), "");
        aiSearchInput.requestFocus();
    }

    private void addAiTopics() {
        String[] topics={"MOVIES", "SERIES", "THRILLERS", "SCI-FI", "COMEDY", "FAMILY", "DRAMA", "ACTION"};
        String[] prompts={"movies", "series", "thriller", "science fiction", "comedy", "family", "drama", "action"};
        List<View> chips=new ArrayList<>();
        for(int i=0;i<topics.length;i++) {
            final int which=i;
            chips.add(chip(topics[i],()->showCuratedPicks(prompts[which],
                which==0?"movie":which==1?"tv":"")));
        }
        addRow("EXPLORE  /  MOVIES & SERIES",chips,a.dp(44));

    }

    /**
     * Content-based ranking adapted from the MIT-licensed Recommenders model. Reuses ORIGINAL upstream JustWatch /
     * Stremio recommendation sources and poster card builder.
     */
    void showCuratedPicks(String q, String kind) { selectedKind=kind;visiblePerRail=12;aiPick(q,kind); }

    /** Resolve real regional offers on demand for metadata-only catalog cards. */
    private View recommendationCard(Search.Title title) {
        View card=titleCard(title);
        card.setOnClickListener(clicked->{
            if(!title.offers.isEmpty()) {showSheet(title,clicked);return;}
            final int requestGeneration=gen;
            android.widget.Toast.makeText(a,"Checking streaming availability...",android.widget.Toast.LENGTH_SHORT).show();
            net.execute(()->{
                Search.Title resolved=title;
                try {
                    for(Search.Title candidate:Search.titles(a,title.title,apps)) {
                        boolean sameId=!title.imdb.isEmpty()&&title.imdb.equals(candidate.imdb);
                        boolean sameTitle=title.title.equalsIgnoreCase(candidate.title)&&title.year.equals(candidate.year);
                        if(sameId||sameTitle) {resolved=candidate;break;}
                    }
                }catch(Exception unavailable){}
                Search.Title ready=resolved;
                a.handler.post(()->{
                    if(closed||gen!=requestGeneration||sheet!=null)return;
                    showSheet(ready,clicked);
                    if(ready.offers.isEmpty())android.widget.Toast.makeText(a,"No verified streaming service found for this title in your region.",android.widget.Toast.LENGTH_LONG).show();
                });
            });
        });
        card.setCameraDistance(a.dp(8000));
        card.setOnFocusChangeListener((v,focused)->{
            boolean motion=android.provider.Settings.Global.getFloat(a.getContentResolver(),android.provider.Settings.Global.ANIMATOR_DURATION_SCALE,1f)>0;
            v.animate().cancel();
            v.animate().scaleX(focused?1.025f:1f).scaleY(focused?1.025f:1f)
                .rotationY(focused&&motion?-3f:0f).rotationX(focused&&motion?1.5f:0f)
                .translationZ(focused?a.dp(8):0).setDuration(motion?160:0).start();
        });
        return card;
    }

    /** Rank only verified catalog objects; IDs map back to the original poster cards. */
    private List<Search.Title> rankTitles(String prompt, List<Search.Title> titles) {
        List<ContentRecommender.Item> items = new ArrayList<>();
        List<Integer> movieIds=new ArrayList<>(),seriesIds=new ArrayList<>(),balanced=new ArrayList<>();
        for(int i=0;i<titles.size();i++)("tv".equals(titles.get(i).type)?seriesIds:movieIds).add(i);
        for(int row=0;row<Math.max(movieIds.size(),seriesIds.size());row++) {
            if(row<movieIds.size())balanced.add(movieIds.get(row));
            if(row<seriesIds.size())balanced.add(seriesIds.get(row));
        }
        for (int i:balanced) {
            Search.Title title=titles.get(i);
            items.add(new ContentRecommender.Item(String.valueOf(i),
                title.title+" "+title.genres+" "+(title.overview == null ? "" : title.overview)));
        }
        List<Search.Title> ranked=new ArrayList<>();
        for (ContentRecommender.Scored scored:ContentRecommender.rank(prompt,items))
            ranked.add(titles.get(Integer.parseInt(scored.id)));
        return ranked;
    }

    void aiPick(String prompt, String type) {
        a.handler.removeCallbacks(fetch);
        final int requestGeneration = ++gen;
        final String queryText = prompt == null ? "" : prompt.trim();
        final String requestLanguage=selectedLanguage;
        final String mood=selectedMood;
        final String requestKind=type.isEmpty()?selectedKind:type;
        list.removeAllViews();
        addNote("Finding movies and series for you...");
        net.execute(() -> {
            AiCatalog.Result fetched;
            try { fetched=AiCatalog.load(a,queryText.isEmpty()?mood:queryText,requestKind,apps,requestLanguage); }
            catch(Exception e) { fetched=new AiCatalog.Result(new ArrayList<>(),"Catalog unavailable. Select RETRY."); }
            AiCatalog.Result result=fetched;
            List<Search.Title> ranked;
            try {ranked=rankTitles(queryText+" "+mood,result.titles);}
            catch(Exception e) {ranked=result.titles;}
            List<Search.Title> ready=ranked;
            a.handler.post(() -> {
                if(closed || gen != requestGeneration)return;
                list.removeAllViews();
                addAiTopics();
                List<View> actions=new ArrayList<>();
                actions.add(chip("RETRY",()->aiPick(queryText,type)));
                actions.add(chip("BROWSE ALL",()->{selectedMood="";selectedKind="";moodButton.setText("MOOD");visiblePerRail=12;aiPick("","");}));
                if(!mood.isEmpty())ready.removeIf(t->!AiCatalog.matchesGenre(t.genres,AiCatalog.genre(mood)));
                if(ready.isEmpty()) {
                    addRow("CATALOG",actions,a.dp(34));addNote(result.message);return;
                }
                addNote(ready.size()+" recommendations • "+result.message+" • Ranked on this TV");
                List<View> movies=new ArrayList<>(),shows=new ArrayList<>();
                int movieCount=0,showCount=0;
                for(Search.Title title:ready) {
                    if(!mood.isEmpty()&&!AiCatalog.matchesGenre(title.genres,AiCatalog.genre(mood)))continue;
                    if("tv".equals(title.type)){if(showCount++>=visiblePerRail)continue;}
                    else if(movieCount++>=visiblePerRail)continue;
                    if("tv".equals(title.type))shows.add(recommendationCard(title));
                    else movies.add(recommendationCard(title));
                }
                if(!movies.isEmpty())addRow("RECOMMENDED MOVIES",movies,a.dp(176));
                if(!shows.isEmpty())addRow("RECOMMENDED SERIES",shows,a.dp(176));
                if(movieCount>visiblePerRail||showCount>visiblePerRail) {
                    List<View> more=new ArrayList<>();
                    more.add(chip("SHOW MORE",()->{visiblePerRail+=12;aiPick(queryText,requestKind);}));
                    addRow("MORE PICKS",more,a.dp(40));
                }
                addNote("Streaming availability varies by region and subscription.");
            });
        });
    }


'''
modern_search = 'final EditText queryEdit;' in data and 'final Activity a;' in data
if modern_search:
    original_header = """        keyScroll.setVisibility(View.GONE);
        queryView.setText("AI DISCOVERY");
        queryView.setTextColor(0xFFB8FFF0);
        queryView.setAlpha(1f);
        LinearLayout col = (LinearLayout) keyScroll.getParent();"""
    modern_header = """        ((View) queryPill.getParent()).setVisibility(View.GONE);
        tabScroll.setVisibility(View.GONE);
        tabDivider.setVisibility(View.GONE);
        LinearLayout col = (LinearLayout) results.getParent();
        FrameLayout.LayoutParams panel = (FrameLayout.LayoutParams) col.getLayoutParams();
        panel.width = ViewGroup.LayoutParams.MATCH_PARENT;
        panel.height = ViewGroup.LayoutParams.MATCH_PARENT;
        panel.setMargins(dp(20), dp(14), dp(20), dp(14));
        col.setLayoutParams(panel);"""
    assert helper.count(original_header) == 1
    helper = helper.replace(original_header, modern_header, 1)
    title_anchor = '        LinearLayout bar = new LinearLayout(a);'
    assert helper.count(title_anchor) >= 1
    helper = helper.replace(title_anchor, """        TextView aiHeading = text(15, Ui.font(a, "semibold"), 1f);
        aiHeading.setText("AI DISCOVERY");
        aiHeading.setTextColor(0xFFB8FFF0);
        if (android.os.Build.VERSION.SDK_INT >= 28) aiHeading.setAccessibilityHeading(true);
        aiHeading.setPadding(0, 0, 0, dp(3));
        aiSearchChrome.addView(aiHeading);
        LinearLayout bar = new LinearLayout(a);""", 1)
    helper = helper.replace('        queryView.setEllipsize(TextUtils.TruncateAt.END);\n', '')
    helper = helper.replace('a.dp(', 'dp(').replace('a.dockOuter', 'dp(8)').replace('a.handler', 'host.handler()')
    helper = helper.replace('    private boolean aiMode, syncingAiInput;', """    private View key(String label, int width, Runnable click) {
        View button = chip(label, click);
        button.setLayoutParams(new LinearLayout.LayoutParams(width, dp(32)));
        button.setPadding(0, 0, 0, 0);
        return button;
    }

    private boolean aiMode, syncingAiInput;""", 1)
data = data.replace(anchor, helper + anchor)
# Compact TV spacing keeps the first poster labels visible below two toolbar rows.
data=data.replace('h.setPadding(a.dockOuter, a.dp(14), 0, a.dp(2));','h.setPadding(a.dockOuter, a.dp(aiMode?6:14), 0, a.dp(2));')
data=data.replace('hs.setPadding(a.dockOuter, a.dp(10), a.dockOuter, a.dp(10));','hs.setPadding(a.dockOuter, a.dp(aiMode?4:10), a.dockOuter, a.dp(aiMode?4:10));')
data=data.replace('height + a.dp(20)','height + a.dp(aiMode?8:20)')
data=data.replace('t.setPadding(a.dockOuter, a.dp(24), a.dockOuter, 0);','t.setPadding(a.dockOuter, a.dp(aiMode?6:24), a.dockOuter, 0);')


# Empty AI searches return to the mood browser, with search tools still visible.
data = data.replace('    void render() {',
    '    void render() {\n        if (aiMode && q().isEmpty()) { openAiChooser(); return; }\n        if (aiMode && !selectedLanguage.isEmpty()) { list.removeAllViews(); addNote("Searching the "+RegionalCatalog.name(selectedLanguage)+" catalogue..."); return; }', 1)
# Regional text entry stays within the selected language catalogue.
data=data.replace('        Search.cancel();\n        render();\n        String q = q();',
    '        Search.cancel();\n        render();\n        if(aiMode && !selectedLanguage.isEmpty()) {\n            if(q().length()>=2)a.handler.postDelayed(fetch,DEBOUNCE_MS);\n            return;\n        }\n        String q = q();',1)
data=data.replace('    void fetchTitles() {',
    '    void fetchTitles() {\n        if(aiMode && !selectedLanguage.isEmpty()) { aiPick(q(),""); return; }',1)
# Keep custom keyboard and hardware/IME input synchronized. Hardware text goes to
# EditText itself when it owns focus; elsewhere retain upstream remote typing.
data = data.replace('    View firstKey() {\n',
    '    View firstKey() {\n        if (aiMode && aiFirstKey != null) return aiKeyboard.getVisibility()==View.VISIBLE?aiFirstKey:aiSearchInput;\n', 1)
data = data.replace('        showQuery();\n        a.handler.removeCallbacks(fetch);',
    '        showQuery();\n        if (aiMode && aiSearchInput != null) {\n            if (!aiSearchInput.getText().toString().equals(query.toString())) {\n                syncingAiInput = true;\n                aiSearchInput.setText(query.toString());\n                aiSearchInput.setSelection(aiSearchInput.length());\n                syncingAiInput = false;\n            }\n            queryView.setText("AI DISCOVERY");\n            queryView.setAlpha(1f);\n        }\n        a.handler.removeCallbacks(fetch);', 1)
data = data.replace('        View f = a.getCurrentFocus();\n        if (mic != null',
    '        View f = a.getCurrentFocus();\n        if (aiMode && f == aiSearchInput) return false;\n        if (mic != null', 1)
# Bypass upstream character/delete interception while the editable field is focused.
data = data.replace('        if (k == KeyEvent.KEYCODE_DEL) {',
    '        if (aiMode && a.getCurrentFocus() == aiSearchInput && k != KeyEvent.KEYCODE_SEARCH && k != KeyEvent.KEYCODE_VOICE_ASSIST) return false;\n        if (k == KeyEvent.KEYCODE_DEL) {', 1)

if modern_search:
    data = data.replace('hs.setPadding(dp(22), dp(8), dp(22), dp(8));',
        'hs.setPadding(dp(22), dp(aiMode ? 3 : 8), dp(22), dp(aiMode ? 3 : 8));', 1)
    data = data.replace('height + dp(16)', 'height + dp(aiMode ? 8 : 16)', 1)
    data = data.replace('t.setPadding(dp(22), dp(20), dp(22), 0);',
        't.setPadding(dp(22), dp(aiMode ? 6 : 20), dp(22), 0);', 1)
    anchor = '        render();\n        String q = q();'
    assert data.count(anchor) == 1
    data = data.replace(anchor, """        render();
        if (aiMode && !selectedLanguage.isEmpty()) {
            if (q().length() >= 2) host.handler().postDelayed(fetch, DEBOUNCE_MS);
            return;
        }
        String q = q();""", 1)
    anchor = '        showQuery();\n        host.handler().removeCallbacks(fetch);'
    assert data.count(anchor) == 1
    data = data.replace(anchor, """        showQuery();
        if (aiMode && aiSearchInput != null && !aiSearchInput.getText().toString().equals(query.toString())) {
            syncingAiInput = true;
            try {
                aiSearchInput.setText(query.toString());
                aiSearchInput.setSelection(aiSearchInput.length());
            } finally {
                syncingAiInput = false;
            }
        }
        host.handler().removeCallbacks(fetch);""", 1)
    data = data.replace('    void rebuildTabs(String q, Map<String, List<Search.InAppResult>> groupedInApp) {',
        '    void rebuildTabs(String q, Map<String, List<Search.InAppResult>> groupedInApp) {\n        if (aiMode) return;', 1)
    anchor = 'boolean dispatch(KeyEvent ev)'
    start = data.index(anchor)
    end = data.index('    LinearLayout firstRow()', start)
    keys = data[start:end]
    keys = keys.replace('queryPill.requestFocus();', '(aiMode && aiSearchInput != null ? aiSearchInput : queryPill).requestFocus();')
    data = data[:start] + keys + data[end:]

# Upstream already includes provider artwork. Place the actual JustWatch IMDb rating
# in the poster overlay; unknown values remain absent rather than invented.
anchor = "        art.addView(logos, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,\n                Gravity.BOTTOM | Gravity.START));"
assert data.count(anchor) == 1, "Poster layout changed"
badge = r'''
        if (t.rating > 0 && t.rating <= 10) {
            TextView imdbBadge = a.text(10, Ui.font(a, "semibold"), 1f);
            imdbBadge.setText(String.format(java.util.Locale.US,"IMDb %.1f",t.rating));
            imdbBadge.setTextColor(0xFFFFD77C);
            imdbBadge.setPadding(a.dp(4), a.dp(3), a.dp(4), a.dp(3));
            imdbBadge.setBackgroundColor(0xBB081015);
            FrameLayout.LayoutParams scoreP = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.TOP | Gravity.RIGHT);
            scoreP.topMargin = a.dp(4);
            scoreP.rightMargin = a.dp(4);
            art.addView(imdbBadge, scoreP);
        }
'''
if modern_search:
    badge = badge.replace('a.dp(', 'dp(').replace('a.text(', 'text(')
data = data.replace(anchor, anchor + "\n" + badge)
search.write_text(data)
# Nuvio and Stremio remain individually selectable when both are installed.
search_api=dest / "Search.java"
api=search_api.read_text()
assert 'Suggestions.stremioAppFor(c, o.pkg)' in api
api=api.replace('        for (Offer o : raw) {','        for (Offer o : raw) {\n            if(TvMediaPolicy.ticketOffer(o.monetization,o.service,o.tech,o.web))continue;',1)
search_api.write_text('// Modified for AI TV (2026): explicit Nuvio routing and no cinema booking offers.\n'+api)
suggestions_api=dest / "Suggestions.java"
api=suggestions_api.read_text()
api=api.replace('"nuvio://detail/" + type + "/" + it.link','TvMediaPolicy.nuvioUri(it.type,it.link)',1)
suggestions_api.write_text('// Modified for AI TV (2026): verified Nuvio title URI routing.\n'+api)

# Make AI visible in the actual default Night Scenes home, not just Classic mode.
scene = dest / "SceneHome.java"
scene_code = scene.read_text()
scene_anchor = '        // Top-right Control Panel Button'
assert scene_code.count(scene_anchor) == 1
scene_integration = r'''
        // AI TV integration in UPSTREAM Night Scenes control strip.
        LinearLayout aiSceneButton = new LinearLayout(host);
        aiSceneButton.setGravity(Gravity.CENTER);
        aiSceneButton.setOrientation(LinearLayout.HORIZONTAL);
        MainActivity.LiquidGlass aiSceneGlass = new MainActivity.LiquidGlass(
                mSize / 2f, 0x6614161C, host.glassSource, host.screenW, host.screenH, host.unit);
        aiSceneGlass.lens = dp(5);
        aiSceneGlass.rimStrength = 0.45f;
        aiSceneButton.setBackground(aiSceneGlass);
        aiSceneButton.setFocusable(true);
        aiSceneButton.setClickable(true);
        TextView aiSceneText = new TextView(host);
        aiSceneText.setText("\u2726 AI");
        Ui.textSize(aiSceneText, 12f);
        aiSceneText.setTypeface(Ui.font(host, "semibold"));
        aiSceneText.setTextColor(Color.WHITE);
        aiSceneButton.addView(aiSceneText, new LinearLayout.LayoutParams(dp(48), dp(20)));
        aiSceneText.setGravity(Gravity.CENTER);
        GradientDrawable aiSceneOutline = new GradientDrawable();
        aiSceneOutline.setCornerRadius(mSize / 2f);
        aiSceneOutline.setColor(Color.TRANSPARENT);
        aiSceneOutline.setStroke(dp(2), Color.WHITE);
        aiSceneButton.setOnFocusChangeListener((v, focused) -> {
            v.setForeground(focused ? aiSceneOutline : null);
            v.animate().cancel();
            v.animate().scaleX(focused ? 1.08f : 1f).scaleY(focused ? 1.08f : 1f)
                    .setDuration(180).setInterpolator(MainActivity.LIFT).start();
            if (focused) { hideShelf(); showDashboard(); }
        });
        aiSceneButton.setOnClickListener(v -> {
            host.showSearch(null);
            if (host.search != null) host.search.openAiChooser();
        });
        LinearLayout.LayoutParams aiSceneParams = new LinearLayout.LayoutParams(dp(58), mSize);
        aiSceneParams.rightMargin = dp(10);
        topRightRow.addView(aiSceneButton, aiSceneParams);

'''
scene_code = scene_code.replace(scene_anchor, scene_integration + scene_anchor)
scene.write_text(scene_code)

# Disable potentially destructive stock-launcher debloating in this preview.
# The user can select Aurora as Home through Android settings, without ADB changes.
settings = dest / "SettingsActivity.java"
settings_text = settings.read_text()
cyt_starts = (
    '        section(tr("CLEANYOURTV (BETA)", "CLEANYOURTV (BETA)"));',
    '        section(I18n.resourceString(SettingsActivity.this, R.string.text_cleanyourtv_beta));',
)
cyt_end = '        // Expensive PackageManager scans (launchers, debloat status) run off the UI thread'
assert sum(settings_text.count(marker) for marker in cyt_starts) == 1, "Unexpected CleanYourTV section header"
assert settings_text.count(cyt_end) == 1, "Unexpected CleanYourTV section boundary"
cyt_start = next(marker for marker in cyt_starts if marker in settings_text)
assert settings_text.index(cyt_start) < settings_text.index(cyt_end), "Unexpected CleanYourTV section order"
settings_text = settings_text.replace(cyt_start,
    '        if (false) { // AI TV preview: disable destructive stock-launcher debloat controls\n' + cyt_start)
settings_text = settings_text.replace(cyt_end, '        }\n\n' + cyt_end)
settings.write_text(settings_text)

# The upstream top-bar key handler explicitly enumerates its controls. Include
# our AI control in that state machine; adding a focusable view alone is insufficient.
scene_code = scene.read_text()
scene_code = scene_code.replace('LinearLayout aiSceneButton = new LinearLayout(host);',
                                'aiSceneButton = new LinearLayout(host);')
scene_code = scene_code.replace('    boolean dispatchKey(KeyEvent ev) {',
    '    private LinearLayout aiSceneButton;\n\n    boolean dispatchKey(KeyEvent ev) {')
if 'boolean searchVisible = searchBtn' in scene_code:
    start = scene_code.index('        // Top Bar navigation')
    end = scene_code.index('            if (k == KeyEvent.KEYCODE_DPAD_DOWN)', start)
    nav = scene_code[start:end]

    def replace_nav_once(old, new):
        global nav
        assert nav.count(old) == 1, "Upstream changed top bar navigation"
        nav = nav.replace(old, new, 1)

    replace_nav_once('f == searchBtn || f == moonBtn',
                     'f == searchBtn || f == aiSceneButton || f == moonBtn')
    assert nav.count('else moonBtn.requestFocus();') == 2
    nav = nav.replace('else moonBtn.requestFocus();', 'else aiSceneButton.requestFocus();')
    replace_nav_once('                    } else if (f == searchBtn) {\n                        moonBtn.requestFocus();',
                     '                    } else if (f == searchBtn) {\n                        aiSceneButton.requestFocus();\n'
                     '                    } else if (f == aiSceneButton) {\n                        moonBtn.requestFocus();')
    replace_nav_once('                    if (f == moonBtn) {\n                        if (searchVisible)',
                     '                    if (f == moonBtn) {\n                        aiSceneButton.requestFocus();\n'
                     '                    } else if (f == aiSceneButton) {\n                        if (searchVisible)')
    scene_code = scene_code[:start] + nav + scene_code[end:]
else:
    scene_code = scene_code.replace('f == whoBar || f == weatherBtn || f == moonBtn',
                                    'f == whoBar || f == weatherBtn || f == aiSceneButton || f == moonBtn')
    scene_code = scene_code.replace('else moonBtn.requestFocus();', 'else aiSceneButton.requestFocus();')
    scene_code = scene_code.replace('} else if (f == weatherBtn) {\n                        moonBtn.requestFocus();',
        '} else if (f == weatherBtn) {\n                        aiSceneButton.requestFocus();\n                    } else if (f == aiSceneButton) {\n                        moonBtn.requestFocus();')
    scene_code = scene_code.replace('if (f == moonBtn) {\n                        if (wxVisible)',
        'if (f == moonBtn) {\n                        aiSceneButton.requestFocus();\n                    } else if (f == aiSceneButton) {\n                        if (wxVisible)')
scene.write_text(scene_code)

# Recent upstream versions already handle the permission return in their
# foreground installer dialog. Retain AI TV's legacy fallback only where needed.
content = updater.read_text()
modern_installer = 'private static void launchSystemInstallerIntent(' in content
if not modern_installer:
    assert 'private static void installWithPackageInstaller(' in content, "Unrecognized updater install flow"
    content = content.replace('    private static final String PREF_NAME',
        '    private static final String PENDING_INSTALL = "pending_install_permission";\n    private static final String PREF_NAME', 1)
content = content.replace('if (name.endsWith(".apk") && !dl.isEmpty())',
    'if ("ai-tv.apk".equals(name) && dl.startsWith("https://github.com/sriram-med/Ai_tv/releases/download/"))')
content = content.replace('String apkUrl = GITHUB_FALLBACK_APK;', 'String apkUrl = "";')
content = content.replace('                prefs(appCtx).edit()\n',
    '                if (apkUrl.isEmpty()) throw new Exception("Release has no AI TV APK");\n                prefs(appCtx).edit()\n', 1)
if not modern_installer:
    content = content.replace('                try {\n                    Intent permIntent',
        '                prefs(activity).edit().putBoolean(PENDING_INSTALL, true).putString("pending_apk",apkFile.getAbsolutePath()).apply();\n                try {\n                    Intent permIntent', 1)
    content = content.replace('                } catch (Throwable ignored) {\n                }\n                return;\n            }\n\n            PackageInstaller pi',
        '                } catch (Throwable unavailable) {\n                    prefs(activity).edit().remove(PENDING_INSTALL).apply();\n                    Toast.makeText(activity, "Open Android Settings and allow AI TV to install apps, then retry Updates.", Toast.LENGTH_LONG).show();\n                }\n                return;\n            }\n            prefs(activity).edit().remove(PENDING_INSTALL).apply();\n\n            PackageInstaller pi', 1)
    method = r'''    /** Resume only an install explicitly requested before opening Android permission settings. */
    public static void resumePendingInstall(Activity activity) {
        if (!prefs(activity).getBoolean(PENDING_INSTALL, false)) return;
        if (Build.VERSION.SDK_INT >= 26 && !activity.getPackageManager().canRequestPackageInstalls()) return;
        prefs(activity).edit().remove(PENDING_INSTALL).apply();
        File apk = new File(prefs(activity).getString("pending_apk", ""));
        prefs(activity).edit().remove("pending_apk").apply();
        try {
            if(apk.getCanonicalFile().getParentFile().equals(getUpdatesFolder(activity).getCanonicalFile())
                && isValidDownloadedApk(activity,apk,null)) installWithPackageInstaller(activity, apk);
        } catch(Exception invalid) {}
    }

'''
    content = content.replace('    private static void copyFile(', method + '    private static void copyFile(', 1)
content = content.replace('"Could not check for updates.",', '"Could not check for updates: " + errorMsg,')
if not modern_installer:
    content = content.replace('            } else if (status == PackageInstaller.STATUS_SUCCESS) {',
        '            } else if (status != PackageInstaller.STATUS_SUCCESS) {\n                Toast.makeText(context, "Update not installed: " + intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE), Toast.LENGTH_LONG).show();\n            } else if (status == PackageInstaller.STATUS_SUCCESS) {')
auto_dialog='                showUpdateAvailableDialog(\n                        activity,\n                        latestVersion,\n                        downloadUrl,\n                        getCachedChangelog(activity),\n                        null);'
assert auto_dialog in content
content=content.replace(auto_dialog,'                downloadAndInstall(activity, downloadUrl, latestVersion, true, null);',1)
updater.write_text(content)
if not modern_installer:
    for activity in [main, settings]:
        code = activity.read_text()
        assert code.count('        super.onResume();') == 1
        code = code.replace('        super.onResume();',
            '        super.onResume();\n        AppUpdater.resumePendingInstall(this);', 1)
        activity.write_text(code)

# Apache-2.0 requires a clear change notice on modified source files.
for edited in [main, search, updater, settings, scene]:
    source_code = edited.read_text(encoding="utf-8")
    edited.write_text("// Modified for AI TV migration preview (2026): UI bridge, safety and update routing.\n" +
                      source_code, encoding="utf-8")

print("Upstream patch applied to pinned Java tvOS Launcher; original UI and licences preserved.")

# Discover Nuvio variants exposed as launchable apps, then preserve upstream's explicit linking.
nuvio=dest / "NuvioCloud.java"
code=nuvio.read_text()
anchor='        List<String> linked = new ArrayList<>(linkedApps(c));'
assert code.count(anchor)==1
code=code.replace(anchor,'''        android.content.pm.PackageManager pm=c.getPackageManager();
        Set<String> discovered=linkedApps(c);
        for(String category:new String[]{android.content.Intent.CATEGORY_LEANBACK_LAUNCHER,android.content.Intent.CATEGORY_LAUNCHER}) {
            android.content.Intent query=new android.content.Intent(android.content.Intent.ACTION_MAIN).addCategory(category);
            for(android.content.pm.ResolveInfo ri:pm.queryIntentActivities(query,0)) {
                String pkg=ri.activityInfo.packageName;
                String label=String.valueOf(ri.loadLabel(pm)).toLowerCase(java.util.Locale.ROOT);
                if(isOfficial(pkg)||label.contains("nuvio"))discovered.add(pkg);
            }
        }
        for(String pkg:discovered)if(!isOfficial(pkg))setLinked(c,pkg,true);
        List<String> linked = new ArrayList<>(discovered);''')
nuvio.write_text('// Modified for AI TV: discover installed Nuvio variants.\n'+code)

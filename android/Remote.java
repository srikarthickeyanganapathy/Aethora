package local.momtv.remote;

import android.app.Activity;
import android.content.Intent;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;

import android.content.ActivityNotFoundException;

import android.view.View;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.content.pm.ActivityInfo;
import android.content.SharedPreferences;
import android.net.*;
import android.os.Bundle;
import android.security.keystore.*;
import android.text.InputType;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.*;
import java.security.cert.*;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.*;
import javax.net.ssl.*;
import org.json.JSONObject;
import static java.nio.charset.StandardCharsets.UTF_8;

public class Remote extends Activity {
    private static final int PORT = 8767;
    private static final String ORIGIN = "https://momtv.invalid";
    private final ExecutorService io = Executors.newCachedThreadPool();
    private final ExecutorService writes = Executors.newSingleThreadExecutor();
    private SharedPreferences prefs;
    private WebView view;
    private SSLSocket active;
    private LinearLayout form;
    private TextView status;
    private volatile int generation;
    private boolean foreground, retry;
    protected void onResume() {
        super.onResume();
        foreground = true;
        if (retry) search(true,null);
    }
    protected void onPause() {
        foreground = false;
        cancelRecording();
        if (view != null && permissionOwner < 0)
            view.evaluateJavascript("typeof RemoteApp !== 'undefined' && RemoteApp.speech.close()", null);
        resumeUntil = 0;
        super.onPause();
    }
    private void waitForLaptop(int id, boolean auto, String message) {
        status.setText(message);
        retry = auto && prefs.contains("host");
        if (retry) status.postDelayed(() -> {
            if (generation==id && foreground && retry) search(true,null);
        },5000);
    }

    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff111214);
        getWindow().setNavigationBarColor(0xff191b1f);
        prefs = getPreferences(0);
        search(true, null);
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private TextView label(String text, int size) {
        TextView v = new TextView(this);
        v.setText(text);
        v.setTextSize(size);
        v.setTextColor(size >= 20 ? 0xfffafafa : 0xffc0c5ce);
        v.setLineSpacing(dp(3),1);
        if (size>=20) v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        v.setPadding(0,dp(8),0,dp(8));
        form.addView(v);
        return v;
    }
    private GradientDrawable surface(int color) {
        GradientDrawable shape = new GradientDrawable();
        shape.setCornerRadius(dp(17));
        shape.setColor(color);
        shape.setStroke(dp(1),0x18ffffff);
        return shape;
    }

    private EditText field(String hint) {
        EditText edit = new EditText(this);
        edit.setBackground(surface(0xff191b1f));
        edit.setTextColor(0xfffafafa);
        edit.setHintTextColor(0xffabadb3);
        edit.setHint(hint);
        edit.setSingleLine();
        edit.setPadding(dp(18),dp(16),dp(18),dp(16));
        form.addView(edit);
        return edit;
    }

    private void button(String text, Runnable action) {
        Button b = new Button(this);
        boolean primary = text.equals("Search again") || text.contains("Pair laptop") || text.equals("Find laptop") || text.contains("\n");
        b.setAllCaps(false);
        b.setMinHeight(dp(56));
        b.setTextSize(16);
        b.setLetterSpacing(0);
        b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        b.setPadding(dp(16),dp(12),dp(16),dp(12));
        b.setTextColor(text.startsWith("Forget") ? 0xffff8a84 : primary ? 0xff111214 : 0xfffafafa);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x558d939d),
            surface(primary ? 0xfffafafa : 0xff22252a),null));
        LinearLayout.LayoutParams layout = new LinearLayout.LayoutParams(-1,-2);
        layout.topMargin=dp(12);
        b.setLayoutParams(layout);
        b.setText(text);
        b.setOnClickListener(v -> action.run());
        form.addView(b);
    }
    private boolean expanded;
    private String lastDisplay, resumeHost;
    private long resumeUntil;

    private void setPreview(boolean full) {
        if (!expanded && !full) return;
        expanded = full;
        getWindow().getDecorView().setSystemUiVisibility(full
            ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
              | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION : View.SYSTEM_UI_FLAG_VISIBLE);
        setRequestedOrientation(full ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                                     : ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
    }

    private void reset() {
        cancelRecording();
        setPreview(false);
        generation++;
        retry = false;
        if (active != null) {
            SSLSocket old = active;
            active = null;
            io.execute(() -> close(old));
        }
        ScrollView page = new ScrollView(this);
        form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(24),dp(48),dp(24),dp(24));
        page.setBackgroundColor(0xff111214);
        page.setFillViewport(true);
        page.addView(form);
        setContentView(page);
        if (view != null) { view.destroy(); view = null; }
        TextView brand = label("Aethora",14);
        brand.setLetterSpacing(.18f);
        brand.setTextColor(0xff98e5b4);
        label("Connect your laptop",30);
        status = label("",17);
    }
    private static void close(Socket s) {
        try { s.close(); } catch (IOException ignored) {}
    }
    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte b: bytes) result.append(String.format(Locale.US,"%02x",b & 255));
        return result.toString();
    }
    private static String display(String id) {
        return id.substring(0,16).toUpperCase(Locale.US).replaceAll("(.{4})","$1 ").trim();
    }
    private void post(int id, Runnable task) {
        runOnUiThread(() -> { if (id == generation) task.run(); });
    }

    private Network wifi() {
        ConnectivityManager cm = getSystemService(ConnectivityManager.class);
        for (Network n : cm.getAllNetworks()) {
            NetworkCapabilities c = cm.getNetworkCapabilities(n);
            if (c != null && c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                    && c.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)) return n;
        }
        return null;
    }

    private void search(boolean auto, String direct) {
        if (!auto) resumeUntil = 0;
        reset();
        int id = generation;
        String saved = prefs.getString("host","");
        status.setText("Looking for your laptop on Wi-Fi…");
        button("Search again", () -> search(true,null));
        button("Find by IP address", () -> {
            retry = false;
            generation++;
            EditText ip = field("192.168.1.5");
            ip.requestFocus();
            button("Find laptop", () -> {
                String value = ip.getText().toString().trim();
                if (value.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}")) search(auto,value);
                else ip.setError("Enter a private IPv4 address");
            });
        });
        if (!saved.isEmpty()) {
            button("Forget laptop on this phone", () -> {
                try {
                    KeyStore store = KeyStore.getInstance("AndroidKeyStore");
                    store.load(null);
                    store.deleteEntry("momtv-device");
                } catch (Exception error) {
                    status.setText("Could not remove device key. Clear Aethora app data.");
                    return;
                }
                prefs.edit().clear().apply();
                search(false,null);
            });
        }
        io.execute(() -> {
            Network network = wifi();
            if (network == null) {
                post(id, () -> waitForLaptop(id,auto,"Connect to the same Wi-Fi as the laptop."));
                return;
            }
            Set<String> seen = new HashSet<>();
            try (DatagramSocket udp = new DatagramSocket()) {
                network.bindSocket(udp);
                udp.setBroadcast(true);
                udp.setSoTimeout(350);
                String query = "MOMTV1 " + UUID.randomUUID().toString().replace("-","");
                byte[] data = query.getBytes(UTF_8);
                List<InetAddress> targets = new ArrayList<>();
                if (direct == null) targets.add(InetAddress.getByName("255.255.255.255"));
                String last = direct == null ? prefs.getString("ip","") : direct;
                if (!last.isEmpty()) {
                    InetAddress ip = InetAddress.getByName(last);
                    if (ip.isSiteLocalAddress()) targets.add(ip);
                }
                for (int i=0; i<7 && generation==id; i++) {
                    if (i%3==0) for (InetAddress t: targets) {
                        try { udp.send(new DatagramPacket(data,data.length,t,PORT)); }
                        catch (IOException ignored) {}
                    }
                    DatagramPacket p = new DatagramPacket(new byte[128],128);
                    try { udp.receive(p); } catch (SocketTimeoutException timeout) { continue; }
                    String reply = new String(p.getData(),0,p.getLength(),UTF_8);
                    if (p.getPort()!=PORT || !p.getAddress().isSiteLocalAddress()
                            || !reply.matches(query + " [0-9a-f]{64}")) continue;
                    String host = reply.substring(query.length()+1);
                    InetAddress addr = p.getAddress();
                    if (!seen.add(host + addr)) continue;
                    if (auto && saved.equals(host)) {
                        post(id, () -> connect(network,addr,host,null));
                        return;
                    }
                    post(id, () -> {
                        status.setText("Select the ID shown in Pairing on your TV.");
                        button(display(host)+"\n"+addr.getHostAddress(), () -> pair(network,addr,host));
                    });
                }
                if (seen.isEmpty() || (auto && !saved.isEmpty())) post(id, () -> waitForLaptop(id,auto,"No laptop found. Start Aethora and check Wi-Fi or try its IP address."));
            } catch (Exception e) {
                post(id, () -> waitForLaptop(id,auto,"Wi-Fi search failed. Check local network access."));
            }
        });
    }

    private void pair(Network network, InetAddress ip, String host) {
        reset();
        status.setText("Open Pairing on the TV. Only continue if this laptop ID matches exactly.");
        label(display(host),21).setTextColor(0xff98e5b4);
        EditText pin = field("10-digit TV code");
        pin.setInputType(InputType.TYPE_CLASS_NUMBER);
        pin.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(10)});
        button("ID matches · Pair laptop", () -> {
            String code = pin.getText().toString().trim();
            if (!code.matches("[0-9]{10}")) { pin.setError("Enter all 10 digits"); return; }
            connect(network,ip,host,code);
        });
        button("Other laptops", () -> search(false,null));
    }

    // Derive a different credential per laptop without exporting the Android Keystore key.
    private static String credential(String host) throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        String alias = "momtv-device";
        if (!store.containsAlias(alias)) {
            KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256","AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_SIGN)
                    .setDigests(KeyProperties.DIGEST_SHA256).build());
            generator.generateKey();
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(store.getKey(alias,null));
        return hex(mac.doFinal(host.getBytes(UTF_8)));
    }

    private static SSLSocketFactory pinned(String host) throws Exception {
        X509TrustManager trust = new X509TrustManager() {
            public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
            public void checkClientTrusted(X509Certificate[] c, String type) throws CertificateException {
                throw new CertificateException();
            }
            public void checkServerTrusted(X509Certificate[] chain, String type) throws CertificateException {
                if (chain==null || chain.length==0) throw new CertificateException();
                chain[0].checkValidity();
                try {
                    String actual = hex(MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded()));
                    if (!actual.equals(host)) throw new CertificateException("Laptop ID mismatch");
                } catch (NoSuchAlgorithmException e) { throw new CertificateException(e); }
            }
        };
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null,new TrustManager[]{trust},null);
        return context.getSocketFactory();
    }

    private void connect(Network network, InetAddress ip, String host, String pin) {
        reset();
        int id = generation;
        status.setText("Verifying laptop…");
        button("Cancel", () -> search(false,null));
        io.execute(() -> {
            SSLSocket link = null;
            try {
                Socket tcp = network.getSocketFactory().createSocket();
                try {
                    tcp.connect(new InetSocketAddress(ip,PORT),3500);
                    link = (SSLSocket)pinned(host).createSocket(tcp,ip.getHostAddress(),PORT,true);
                } catch (Exception failure) { close(tcp); throw failure; }
                link.setSoTimeout(8000);
                link.setTcpNoDelay(true);
                link.startHandshake();
                if (id!=generation) { close(link); return; }
                BufferedWriter out = new BufferedWriter(new OutputStreamWriter(link.getOutputStream(),UTF_8));
                BufferedReader in = new BufferedReader(new InputStreamReader(link.getInputStream(),UTF_8));
                JSONObject hello = new JSONObject().put("secret",credential(host));
                if (pin!=null) hello.put("pin",pin);
                out.write(hello.toString()+"\n");
                out.flush();
                String welcome = in.readLine();
                if (!"welcome".equals(new JSONObject(welcome).optString("type"))) {
                    close(link);
                    post(id, () -> {
                        pair(network,ip,host);
                        Toast.makeText(this,"Open Pairing for a fresh code",Toast.LENGTH_LONG).show();
                    });
                    return;
                }
                link.setSoTimeout(45000);
                SSLSocket ready = link;
                runOnUiThread(() -> {
                    if (id!=generation) { close(ready); return; }
                    prefs.edit().clear().putString("host",host).putString("ip",ip.getHostAddress()).apply();
                    active = ready;
                    showRemote(id,ready,in,out,welcome);
                });
            } catch (Exception e) {
                if (link!=null) close(link);
                post(id, () -> {
                    if (pin == null && host.equals(prefs.getString("host",""))) {
                        waitForLaptop(id, true, "Reconnecting to the saved laptop…");
                        return;
                    }
                    search(false,null);
                    Toast.makeText(this,"Could not verify or reach the laptop",Toast.LENGTH_LONG).show();
                });
            }
        });
    }

    private static final int MIC = 105;
    private SpeechRecognizer recognizer;
    private int permissionOwner = -1;
    private String permissionTicket;

    private void cancelRecording() {
        SpeechRecognizer old = recognizer;
        recognizer = null;
        if (old != null) {
            old.cancel();
            old.destroy();
        }
    }

    private void micResult(String ticket, String text, String error) {
        if (view != null) view.evaluateJavascript("RemoteApp.speech.audio(" +
            JSONObject.quote(ticket) + "," + JSONObject.quote(text) + "," + JSONObject.quote(error) + ")", null);
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] grants) {
        super.onRequestPermissionsResult(code, permissions, grants);
        if (code != MIC) return;
        int owner = permissionOwner;
        permissionOwner = -1;
        if (owner == generation) {
            micResult(permissionTicket, "", grants.length > 0 && grants[0] == 0 ?
                "permission-ready" : "Allow microphone access in Android settings.");
        }
    }

    // WebMessagePort callbacks and SpeechRecognizer callbacks run on the UI thread.
    private void recordCommand(String ticket, String locale) {
        if (!foreground || view == null) return;
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != 0) {
            permissionTicket = ticket;
            permissionOwner = generation;
            requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO}, MIC);
            return;
        }
        cancelRecording();
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            micResult(ticket, "", "unavailable");
            return;
        }
        final int id = generation;
        try {
            final SpeechRecognizer current = SpeechRecognizer.createSpeechRecognizer(this);
            recognizer = current;
            current.setRecognitionListener(new RecognitionListener() {
                private void finish(String text, String error) {
                    if (recognizer != current) return;
                    recognizer = null;
                    current.destroy();
                    if (id == generation && foreground) micResult(ticket, text, error);
                }
                public void onResults(Bundle result) {
                    ArrayList<String> lines = result.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    String text = lines == null || lines.isEmpty() ? "" : lines.get(0).trim();
                    finish(text, text.isEmpty() ? "quiet" : "");
                }
                public void onError(int error) {
                    switch (error) {
                        case SpeechRecognizer.ERROR_NO_MATCH:
                        case SpeechRecognizer.ERROR_SPEECH_TIMEOUT: finish("", "quiet"); break;
                        case SpeechRecognizer.ERROR_NETWORK:
                        case SpeechRecognizer.ERROR_NETWORK_TIMEOUT: finish("", "Check the phone’s internet connection."); break;
                        default: finish("", "Phone speech recognition unavailable. Try again or switch language.");
                    }
                }
                public void onReadyForSpeech(Bundle params) {}
                public void onBeginningOfSpeech() {
                    if (recognizer == current && id == generation && foreground) micResult(ticket, "", "started");
                }
                public void onRmsChanged(float rms) {}
                public void onBufferReceived(byte[] buffer) {}
                public void onEndOfSpeech() {}
                public void onPartialResults(Bundle results) {
                    if (recognizer != current || id != generation || !foreground || results == null) return;
                    ArrayList<String> words = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (words != null && !words.isEmpty()) micResult(ticket, words.get(0), "partial");
                }
                public void onEvent(int type, Bundle params) {}
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, locale);
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            current.startListening(intent);
        } catch (RuntimeException unavailable) {
            cancelRecording();
            micResult(ticket, "", "unavailable");
        }
    }

    private void showRemote(int id, SSLSocket link, BufferedReader in, BufferedWriter out, String welcome) {
        view = new WebView(this);
        view.setBackgroundColor(0xff111214);
        view.setOverScrollMode(View.OVER_SCROLL_NEVER);
        WebSettings settings = view.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        view.setWebViewClient(new WebViewClient(){
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) { return true; }
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String path = uri.getPath();
                if ("https".equals(uri.getScheme()) && "momtv.invalid".equals(uri.getAuthority())
                        && Arrays.asList("/index.html","/voice.js","/remote-input.js","/live-screen.js","/aethvyr-remote.js","/icon.svg",
                            "/brand-airtelxstream.jpg","/brand-hotstar.jpg","/brand-local.png","/brand-netflix.jpg","/brand-netmirror.ico","/brand-youtube.jpg","/brand-zee5.jpg").contains(path)) {
                    String mime = path.endsWith(".jpg") ? "image/jpeg" : path.endsWith(".ico") ? "image/x-icon" :
                            path.endsWith(".png") ? "image/png" : path.endsWith(".html")?"text/html":path.endsWith(".svg")?"image/svg+xml":"application/javascript";
                    try { return new WebResourceResponse(mime,"UTF-8",getAssets().open(path.substring(1))); }
                    catch (IOException ignored) {}
                }
                return new WebResourceResponse("text/plain","UTF-8",null);
            }
            public void onPageFinished(WebView v, String url) {
                if (v!=view || !url.equals(ORIGIN+"/index.html")) return;
                WebMessagePort[] ports = v.createWebMessageChannel();
                WebMessagePort nativePort = ports[0];
                nativePort.setWebMessageCallback(new WebMessagePort.WebMessageCallback(){
                    public void onMessage(WebMessagePort port, WebMessage message) {
                        if (id!=generation) return;
                        String data = message.getData();
                        if ("mic:finish".equals(data)) {
                            if (recognizer != null) recognizer.stopListening();
                            return;
                        }
                        if ("mic:cancel".equals(data)) { cancelRecording(); return; }
                        if (data != null && data.matches("mic:start:[0-9]{1,16}:(ta|en)-IN")) {
                            String[] args = data.split(":");
                            recordCommand(args[2], args[3]);
                            return;
                        }
                        if (data != null && data.startsWith("display:") && data.length() <= 40) {
                            lastDisplay = data.substring(8);
                            return;
                        }
                        if ("preview:full".equals(data) || "preview:exit".equals(data)) {
                            setPreview("preview:full".equals(data));
                            return;
                        }
                        writes.execute(() -> {
                            if ("close".equals(data)) { close(link); return; }
                            try { out.write(data); out.newLine(); out.flush(); }
                            catch (IOException e) { close(link); }
                        });
                    }
                });
                v.postWebMessage(new WebMessage("momtv",new WebMessagePort[]{ports[1]}),Uri.parse(ORIGIN));
                String packetWelcome = welcome;
                if (foreground && android.os.SystemClock.elapsedRealtime() < resumeUntil &&
                        prefs.getString("host","").equals(resumeHost) && lastDisplay != null) {
                    try { packetWelcome = new JSONObject(welcome).put("resume_live", lastDisplay).toString(); }
                    catch (Exception ignored) {}
                }
                resumeUntil = 0;
                nativePort.postMessage(new WebMessage(packetWelcome));
                io.execute(() -> {
                    try {
                        String line;
                        while (id==generation && (line=in.readLine())!=null) {
                            String packet = line;
                            post(id, () -> nativePort.postMessage(new WebMessage(packet)));
                        }
                    } catch (IOException ignored) {}
                    finally { post(id, () -> {
                        if (foreground && expanded) {
                            resumeHost = prefs.getString("host","");
                            resumeUntil = android.os.SystemClock.elapsedRealtime() + 30000;
                        }
                        search(true,null);
                    }); }
                });
            }
        });
        setContentView(view);
        view.loadUrl(ORIGIN+"/index.html");
    }

    public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus && expanded) setPreview(true);
    }

    public void onBackPressed() {
        if (view!=null) {
            int id = generation;
            view.evaluateJavascript("typeof RemoteApp !== 'undefined' && RemoteApp.back()", result -> {
                if (generation == id && !"true".equals(result)) search(false,null);
            });
        }
        else super.onBackPressed();
    }
    protected void onDestroy() {
        cancelRecording();
        generation++;
        if (active!=null) io.execute(() -> close(active));
        if (view!=null) view.destroy();
        io.shutdown();
        writes.shutdownNow();
        super.onDestroy();
    }
}

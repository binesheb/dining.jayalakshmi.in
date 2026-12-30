package in.jayalakshmi.dining;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.view.WindowManager;
public class MainActivity extends Activity {
 private WebView web; private ForceUpdate updater;
 private String path="/kiosk", home;
 private boolean employee; private final android.os.Handler clock=new android.os.Handler(android.os.Looper.getMainLooper()); private String day(){return java.time.LocalDate.now(java.time.ZoneId.of("Asia/Kolkata")).toString();} private boolean locked(){return employee&&day().equals(getSharedPreferences("employee-lock",0).getString("day",""));}
 private final Runnable tick=new Runnable(){public void run(){if(employee&&web!=null&&updater!=null&&!updater.blocked()){if(locked())showLock();else if(web.getParent()==null)setContentView(web);}clock.postDelayed(this,1000);}};
 private android.widget.TextView lockView; private void showLock(){if(lockView==null){lockView=new android.widget.TextView(this);lockView.setGravity(17);lockView.setPadding(32,32,32,32);lockView.setTextSize(22);lockView.setText("You have already submitted your meal requirements for today.\nAvailable again tomorrow.");}if(lockView.getParent()==null)setContentView(lockView);}
 public final class DailyLock { @JavascriptInterface public boolean lockedToday(){return locked();} @JavascriptInterface public boolean recordSuccess(){boolean ok=getSharedPreferences("employee-lock",0).edit().putString("day",day()).commit();if(ok)runOnUiThread(()->showLock());return ok;} }
 private void configure(){try{String p=getPackageManager().getApplicationInfo(getPackageName(),android.content.pm.PackageManager.GET_META_DATA).metaData.getString("dining.homePath");if(("/hr".equals(p)&&getPackageName().endsWith(".hr"))||"/vendor".equals(p)||"/employee".equals(p)||("/".equals(p)&&getPackageName().endsWith(".admin")))path=p;}catch(android.content.pm.PackageManager.NameNotFoundException e){throw new IllegalStateException(e);}home="https://dining.jayalakshmi.in"+path;}
 private boolean allowed(Uri u){return "https".equals(u.getScheme())&&"dining.jayalakshmi.in".equals(u.getHost())&&(u.getPort()==-1||u.getPort()==443)&&(path.equals(u.getPath())||("/".equals(path)&&"/login".equals(u.getPath()))||("/hr".equals(path)&&"/hr/login".equals(u.getPath())))&&u.getQuery()==null;}
 private void immersive(){getWindow().getDecorView().setSystemUiVisibility(5894);}
 @Override public void onWindowFocusChanged(boolean focus){super.onWindowFocusChanged(focus);if(focus&&!employee&&"/kiosk".equals(path))immersive();}
 @Override public void onCreate(Bundle b){super.onCreate(b);employee=getPackageName().endsWith(".employee");configure();clock.post(tick);if(!employee&&"/kiosk".equals(path)){getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);immersive();}updater=new ForceUpdate(this,()->{if(web==null)openWeb();else if(locked())showLock();else setContentView(web);});updater.start();}
 private void openWeb(){web=new WebView(this);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);if(employee)web.addJavascriptInterface(new DailyLock(),"DiningDailyLock");web.setWebViewClient(new WebViewClient(){
 @Override public void onPageFinished(WebView v,String url){if(employee&&allowed(Uri.parse(url)))v.evaluateJavascript("(()=>{if(window.__employeeGuard)return;window.__employeeGuard=true;const original=window.fetch.bind(window);let sending=false;window.fetch=async function(input,options){const url=new URL(typeof input===\"string\"?input:input.url,location.href);if(url.origin!==location.origin||url.pathname!==\"/api/submissions\"||(options?.method||\"GET\").toUpperCase()!==\"POST\")return original(input,options);if(sending||DiningDailyLock.lockedToday())throw Error(\"Already submitted or processing\");sending=true;try{const r=await original(input,options);if(r.ok&&(await r.clone().json()).recorded){if(!DiningDailyLock.recordSuccess())throw Error(\"Cannot persist daily lock\");}return r;}finally{sending=false;}};document.querySelector(\"#commit\").addEventListener(\"click\",e=>{if(DiningDailyLock.lockedToday()){e.preventDefault();e.stopImmediatePropagation();}},true);})()",null);}

 @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return r.isForMainFrame()&&!allowed(r.getUrl());}
 @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame())v.postDelayed(()->{if(!isFinishing()&&!isDestroyed())v.loadUrl(home);},5000);}
 });if(locked())showLock();else setContentView(web);web.loadUrl(home);}
 @Override public void onBackPressed(){if(updater!=null&&updater.blocked())return;if(employee||!"/kiosk".equals(path))super.onBackPressed();else immersive();}
 @Override protected void onResume(){super.onResume();if(updater!=null)updater.resume();}
 @Override protected void onDestroy(){clock.removeCallbacksAndMessages(null);if(updater!=null)updater.stop();super.onDestroy();}
}

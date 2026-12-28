package in.jayalakshmi.dining;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.view.WindowManager;
public class MainActivity extends Activity {
 private WebView web; private ForceUpdate updater;
 private String path="/kiosk", home;
 private void configure(){try{String p=getPackageManager().getApplicationInfo(getPackageName(),android.content.pm.PackageManager.GET_META_DATA).metaData.getString("dining.homePath");if("/vendor".equals(p)||"/employee".equals(p))path=p;}catch(android.content.pm.PackageManager.NameNotFoundException e){throw new IllegalStateException(e);}home="https://dining.jayalakshmi.in"+path;}
 private boolean allowed(Uri u){return "https".equals(u.getScheme())&&"dining.jayalakshmi.in".equals(u.getHost())&&(u.getPort()==-1||u.getPort()==443)&&path.equals(u.getPath())&&u.getQuery()==null;}
 private void immersive(){getWindow().getDecorView().setSystemUiVisibility(5894);}
 @Override public void onWindowFocusChanged(boolean focus){super.onWindowFocusChanged(focus);if(focus&&"/kiosk".equals(path))immersive();}
 @Override public void onCreate(Bundle b){super.onCreate(b);configure();if("/kiosk".equals(path)){getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);immersive();}updater=new ForceUpdate(this,()->{if(web==null)openWeb();else setContentView(web);});updater.start();}
 private void openWeb(){web=new WebView(this);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);web.setWebViewClient(new WebViewClient(){
 @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return r.isForMainFrame()&&!allowed(r.getUrl());}
 @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame())v.postDelayed(()->{if(!isFinishing()&&!isDestroyed())v.loadUrl(home);},5000);}
 });setContentView(web);web.loadUrl(home);}
 @Override public void onBackPressed(){if(updater!=null&&updater.blocked())return;if(!"/kiosk".equals(path))super.onBackPressed();else immersive();}
 @Override protected void onResume(){super.onResume();if(updater!=null)updater.resume();}
 @Override protected void onDestroy(){if(updater!=null)updater.stop();super.onDestroy();}
}

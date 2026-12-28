package in.jayalakshmi.dining;
import android.app.Activity;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.*;
import android.view.WindowManager;
public class MainActivity extends Activity {
 private WebView web;
 private final String home="https://dining.jayalakshmi.in/kiosk";
 private boolean allowed(Uri u){return "https".equals(u.getScheme())&&"dining.jayalakshmi.in".equals(u.getHost())&&(u.getPort()==-1||u.getPort()==443)&&"/kiosk".equals(u.getPath())&&u.getQuery()==null;}
 private void immersive(){getWindow().getDecorView().setSystemUiVisibility(5894);}
 @Override public void onWindowFocusChanged(boolean focus){super.onWindowFocusChanged(focus);if(focus)immersive();}
 @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);immersive();web=new WebView(this);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setSupportMultipleWindows(false);web.setWebViewClient(new WebViewClient(){
 @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return r.isForMainFrame()&&!allowed(r.getUrl());}
 @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame())v.postDelayed(()->{if(!isFinishing()&&!isDestroyed())v.loadUrl(home);},5000);}
 });setContentView(web);web.loadUrl(home);}
 @Override public void onBackPressed(){immersive();}
}

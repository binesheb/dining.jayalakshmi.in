package in.jayalakshmi.dining;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.View;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.util.Arrays;
import org.json.*;

final class ForceUpdate {
 private final Activity a; private final Runnable ready; private final Handler h=new Handler(Looper.getMainLooper());
 private final String asset,prefix; private final long installed; private boolean busy,blocked=true,installing; private LinearLayout panel; private TextView message; private Button retry;
 private final android.content.SharedPreferences prefs;
 ForceUpdate(Activity a,Runnable ready){this.a=a;this.ready=ready;boolean vendor=a.getPackageName().endsWith(".vendor");asset=vendor?"dining-vendor":"dining";prefix=vendor?"vendor-v":"v";prefs=a.getSharedPreferences("required-update",0);try{installed=a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionCode;}catch(Exception e){throw new IllegalStateException(e);}}
 boolean blocked(){return blocked;}
 void start(){gate("Checking for required updates…");check();h.postDelayed(tick,60000);}
 private final Runnable tick=new Runnable(){public void run(){check();h.postDelayed(this,60000);}};
 void stop(){h.removeCallbacksAndMessages(null);}
 void resume(){if(installing){installing=false;gate("Update installation required.");}check();}
 private void gate(String text){blocked=true;if(panel==null){panel=new LinearLayout(a);panel.setOrientation(1);panel.setGravity(17);panel.setPadding(32,32,32,32);message=new TextView(a);message.setTextSize(20);message.setGravity(17);panel.addView(message);retry=new Button(a);retry.setText("Retry update");retry.setOnClickListener(v->check());panel.addView(retry);}if(panel.getParent()==null)a.setContentView(panel);message.setText(text);retry.setEnabled(!busy);}
 private void check(){if(busy||installing||a.isFinishing()||a.isDestroyed())return;busy=true;if(retry!=null)retry.setEnabled(false);new Thread(()->{try{JSONObject release=find();long version=release.getLong("code");long required=Math.max(version,prefs.getLong("required",0));if(!prefs.edit().putLong("required",required).commit())throw new IOException("Cannot persist update policy");if(required<=installed){h.post(()->{busy=false;if(blocked){blocked=false;ready.run();}});return;}h.post(()->gate("Update required. Downloading verified application…"));if(version<required)throw new IOException("Required release unavailable");String tag=release.getString("tag");String base="https://github.com/binesheb/dining.jayalakshmi.in/releases/download/"+tag+"/"+asset+".apk";String expected=read(base+".sha256",4096).trim().split("\\s+")[0];if(!expected.matches("[0-9a-fA-F]{64}"))throw new IOException("Invalid checksum");File file=new File(a.getCacheDir(),"required-update.apk");download(base,file,expected);verify(file,required);h.post(()->{busy=false;gate("Update verified. Installation required.");install(file);});}catch(Exception e){h.post(()->{busy=false;gate("Update check or download failed. Retrying automatically.");h.postDelayed(()->check(),15000);});}}).start();}
 private JSONObject find()throws Exception{long best=-1;String tag=null;for(int page=1;page<=10;page++){JSONArray arr=new JSONArray(read("https://api.github.com/repos/binesheb/dining.jayalakshmi.in/releases?per_page=100&page="+page,8000000));for(int i=0;i<arr.length();i++){JSONObject x=arr.getJSONObject(i);String t=x.getString("tag_name");if(x.optBoolean("draft")||x.optBoolean("prerelease")||!t.startsWith(prefix))continue;String v=t.substring(prefix.length());if(!v.matches("0\\.0\\.[0-9]+"))continue;long n=Long.parseLong(v.substring(4));if(n>best){best=n;tag=t;}}if(arr.length()<100)break;}if(tag==null)throw new IOException("No stable release");return new JSONObject().put("code",best).put("tag",tag);}
 private InputStream open(String url)throws Exception{HttpURLConnection c=(HttpURLConnection)new URL(url).openConnection();c.setConnectTimeout(15000);c.setReadTimeout(30000);c.setRequestProperty("User-Agent","Jayalakshmi-Dining-Android");if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());return c.getInputStream();}
 private String read(String url,int max)throws Exception{try(InputStream in=open(url);ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){if(out.size()+n>max)throw new IOException("Response too large");out.write(b,0,n);}return out.toString("UTF-8");}}
 private void download(String url,File f,String expected)throws Exception{MessageDigest md=MessageDigest.getInstance("SHA-256");try(InputStream in=open(url);FileOutputStream out=new FileOutputStream(f)){byte[] b=new byte[16384];int n;long total=0;while((n=in.read(b))!=-1){total+=n;if(total>100000000)throw new IOException("APK too large");md.update(b,0,n);out.write(b,0,n);}}StringBuilder hex=new StringBuilder();for(byte b:md.digest())hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));if(!hex.toString().equalsIgnoreCase(expected)){f.delete();throw new IOException("Checksum mismatch");}}
 private void verify(File f,long version)throws Exception{PackageManager pm=a.getPackageManager();PackageInfo p=pm.getPackageArchiveInfo(f.getPath(),PackageManager.GET_SIGNATURES),current=pm.getPackageInfo(a.getPackageName(),PackageManager.GET_SIGNATURES);if(p==null||!a.getPackageName().equals(p.packageName)||p.versionCode!=version||p.versionCode<=installed||p.signatures==null||!Arrays.equals(p.signatures,current.signatures))throw new IOException("APK identity mismatch");}
 private void install(File f){try{if(!a.getPackageManager().canRequestPackageInstalls()){installing=true;a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+a.getPackageName())));return;}PackageInstaller pi=a.getPackageManager().getPackageInstaller();PackageInstaller.SessionParams p=new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);p.setAppPackageName(a.getPackageName());int id=pi.createSession(p);try(PackageInstaller.Session s=pi.openSession(id);InputStream in=new FileInputStream(f);OutputStream out=s.openWrite("base.apk",0,f.length())){byte[] b=new byte[16384];int n;while((n=in.read(b))!=-1)out.write(b,0,n);s.fsync(out);Intent intent=new Intent(a,UpdateResult.class);PendingIntent result=PendingIntent.getBroadcast(a,id,intent,PendingIntent.FLAG_UPDATE_CURRENT|(Build.VERSION.SDK_INT>=31?PendingIntent.FLAG_MUTABLE:0));s.commit(result.getIntentSender());installing=true;}}catch(Exception e){installing=false;gate("Installation failed. Retry update.");}}
}

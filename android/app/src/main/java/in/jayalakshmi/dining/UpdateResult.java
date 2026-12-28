package in.jayalakshmi.dining;
import android.content.*;
import android.content.pm.PackageInstaller;
public class UpdateResult extends BroadcastReceiver {
 @Override public void onReceive(Context c,Intent i){int status=i.getIntExtra(PackageInstaller.EXTRA_STATUS,PackageInstaller.STATUS_FAILURE);if(status==PackageInstaller.STATUS_PENDING_USER_ACTION){Intent confirm=i.getParcelableExtra(Intent.EXTRA_INTENT);if(confirm!=null){confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);c.startActivity(confirm);}}else if(status!=PackageInstaller.STATUS_SUCCESS){Intent retry=new Intent(c,MainActivity.class);retry.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP);c.startActivity(retry);}}
}
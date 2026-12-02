package com.uafica.churchconnect;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import com.google.firebase.messaging.FirebaseMessagingService;
import com.google.firebase.messaging.RemoteMessage;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.Map;

// Test-branch notification handler; the preview build loads the matching test-branch website.
public class ChurchConnectMessagingService extends FirebaseMessagingService {
    private static final String PREFS = "church_connect_notifications";
    private static final int MAX_HISTORY = 100;

    @Override
    public void onMessageReceived(RemoteMessage message) {
        Map<String, String> data = message.getData();
        RemoteMessage.Notification remoteNotification = message.getNotification();
        String title = remoteNotification != null && remoteNotification.getTitle() != null
            ? remoteNotification.getTitle() : data.getOrDefault("title", "Church Connect");
        String body = remoteNotification != null && remoteNotification.getBody() != null
            ? remoteNotification.getBody() : data.getOrDefault("body", "There is a new church update.");
        String targetPage = data.getOrDefault("targetPage", "home");
        String targetId = data.getOrDefault("targetId", "");
        String contentType = data.getOrDefault("contentType", "");
        String notificationId = data.getOrDefault("notificationId",
            String.valueOf(System.currentTimeMillis()));

        saveToHistory(notificationId, title, body, targetPage, targetId, contentType);

        Intent openApp = new Intent(this, MainActivity.class);
        openApp.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        openApp.putExtra("targetPage", targetPage);
        openApp.putExtra("targetId", targetId);
        openApp.putExtra("contentType", contentType);
        openApp.putExtra("title", title);
        openApp.putExtra("body", body);
        openApp.putExtra("notificationId", notificationId);

        PendingIntent pendingIntent = PendingIntent.getActivity(
            this, notificationId.hashCode(), openApp,
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
            ? new Notification.Builder(this, MainActivity.NOTIFICATION_CHANNEL_ID)
            : new Notification.Builder(this);
        builder.setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(new Notification.BigTextStyle().bigText(body))
            .setAutoCancel(true)
            .setContentIntent(pendingIntent);

        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (manager != null) manager.notify(notificationId.hashCode(), builder.build());
    }

    private void saveToHistory(String id, String title, String body,
            String targetPage, String targetId, String contentType) {
        try {
            SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
            JSONArray oldItems = new JSONArray(prefs.getString("items", "[]"));
            JSONArray items = new JSONArray();
            JSONObject item = new JSONObject();
            item.put("id", id);
            item.put("title", title);
            item.put("body", body);
            item.put("targetPage", targetPage);
            item.put("targetId", targetId);
            item.put("contentType", contentType);
            item.put("receivedAt", System.currentTimeMillis());
            item.put("read", false);
            items.put(item);
            for (int i = 0; i < oldItems.length() && items.length() < MAX_HISTORY; i++) {
                JSONObject previous = oldItems.optJSONObject(i);
                if (previous != null && !id.equals(previous.optString("id"))) items.put(previous);
            }
            prefs.edit().putString("items", items.toString()).apply();
        } catch (Exception e) {
            android.util.Log.e("ChurchConnect", "Could not save notification history", e);
        }
    }
}

// Firebase sign-in compatibility rebuild trigger

// Rebuild after Firebase Auth readiness fix.

// Rebuild trigger: direct WebView document loading.

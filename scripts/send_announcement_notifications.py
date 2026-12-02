import json
import os
from datetime import datetime, timezone

import firebase_admin
from firebase_admin import credentials, firestore, messaging


PROJECT_ID = "church-connect-uafica"
TOPIC = "church_connect_members"
CONTROL_DOC = ("notificationAutomation", "announcements")
DELIVERY_COLLECTION = "notificationDeliveries"


def main():
    raw_credentials = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not raw_credentials:
        raise RuntimeError(
            "GitHub secret FIREBASE_SERVICE_ACCOUNT_JSON is missing or empty."
        )

    service_account_info = json.loads(raw_credentials)
    app = firebase_admin.initialize_app(
        credentials.Certificate(service_account_info),
        {"projectId": PROJECT_ID},
    )
    db = firestore.client(app=app)

    control_ref = db.collection(CONTROL_DOC[0]).document(CONTROL_DOC[1])
    control_snapshot = control_ref.get()

    # First run establishes a baseline. Existing announcements are not sent.
    if not control_snapshot.exists:
        control_ref.set({
            "startedAt": firestore.SERVER_TIMESTAMP,
            "createdAt": firestore.SERVER_TIMESTAMP,
            "note": "Baseline created; only announcements published after this point are eligible.",
        })
        print("Baseline created. No notifications sent on this first run.")
        return

    started_at = control_snapshot.get("startedAt")
    if started_at is None:
        raise RuntimeError("Notification baseline exists but has no startedAt value.")

    sent_count = 0
    skipped_count = 0
    announcements = db.collection("announcements").where(
        "published", "==", True
    ).stream()

    for announcement in announcements:
        data = announcement.to_dict() or {}
        created_at = data.get("createdAt")

        if created_at is None or created_at <= started_at:
            skipped_count += 1
            continue

        delivery_ref = db.collection(DELIVERY_COLLECTION).document(
            f"announcement_{announcement.id}"
        )
        if delivery_ref.get().exists:
            skipped_count += 1
            continue

        title = str(data.get("title") or "New church announcement").strip()
        body = str(data.get("message") or "A new announcement has been published.").strip()
        if len(body) > 180:
            body = body[:177].rstrip() + "..."

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data={
                "targetPage": "announcements",
                "targetId": announcement.id,
                "contentType": "announcement",
            },
            topic=TOPIC,
        )

        message_id = messaging.send(message, app=app)
        delivery_ref.set({
            "contentType": "announcement",
            "contentId": announcement.id,
            "sentAt": firestore.SERVER_TIMESTAMP,
            "fcmMessageId": message_id,
        })
        sent_count += 1
        print(f"Sent announcement notification for document {announcement.id}")

    print(
        f"Finished. Sent: {sent_count}; skipped: {skipped_count}."
    )


if __name__ == "__main__":
    main()

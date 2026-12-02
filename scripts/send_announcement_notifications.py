import json

# Trigger test-branch check for newly published content.

# Test-branch update to trigger a content notification check.
import os

import firebase_admin
from firebase_admin import credentials, firestore, messaging

PROJECT_ID = "church-connect-uafica"
TOPIC = "church_connect_members"
DELIVERY_COLLECTION = "notificationDeliveries"

CONTENT_TYPES = [
    ("announcements", "announcement", "announcements"),
    ("events", "event", "events"),
    ("flyers", "flyer", "flyers"),
]


def notification_text(content_type, data):
    title = str(data.get("title") or {
        "announcement": "New church announcement",
        "event": "New church event",
        "flyer": "New church flyer",
    }[content_type]).strip()

    if content_type == "event":
        parts = [str(data.get("description") or "").strip()]
        date_time = " ".join(
            part for part in [
                str(data.get("date") or "").strip(),
                str(data.get("time") or "").strip(),
            ] if part
        )
        venue = str(data.get("venue") or "").strip()
        if date_time:
            parts.append(date_time)
        if venue:
            parts.append(venue)
        body = " · ".join(part for part in parts if part)
        if not body:
            body = "A new church event has been published."
    elif content_type == "flyer":
        body = "A new church flyer has been published. Open Church Connect to view it."
    else:
        body = str(data.get("message") or "A new announcement has been published.").strip()

    if len(body) > 180:
        body = body[:177].rstrip() + "..."
    return title[:100] or "Church Connect update", body


def process_collection(db, app, collection, content_type, target_page):
    control_ref = db.collection("notificationAutomation").document(collection)
    control_snapshot = control_ref.get()

    # First run establishes a separate baseline for this content type.
    if not control_snapshot.exists:
        control_ref.set({
            "startedAt": firestore.SERVER_TIMESTAMP,
            "createdAt": firestore.SERVER_TIMESTAMP,
            "note": f"Baseline created; only {collection} published after this point are eligible.",
        })
        print(f"{collection}: baseline created; no historical notifications sent.")
        return 0, 0

    started_at = control_snapshot.get("startedAt")
    if started_at is None:
        raise RuntimeError(f"Notification baseline for {collection} has no startedAt value.")

    sent_count = 0
    skipped_count = 0
    for item in db.collection(collection).where("published", "==", True).stream():
        data = item.to_dict() or {}
        created_at = data.get("createdAt")
        if created_at is None or created_at <= started_at:
            skipped_count += 1
            continue

        delivery_ref = db.collection(DELIVERY_COLLECTION).document(
            f"{content_type}_{item.id}"
        )
        if delivery_ref.get().exists:
            skipped_count += 1
            continue

        title, body = notification_text(content_type, data)
        message = messaging.Message(
            # Data-only high-priority messages ensure the Android service can
            # save the item to local history and create a tappable notification.
            data={
                "title": title,
                "body": body,
                "targetPage": target_page,
                "targetId": item.id,
                "contentType": content_type,
                "notificationId": f"{content_type}_{item.id}",
            },
            android=messaging.AndroidConfig(priority="high"),
            topic=TOPIC,
        )
        message_id = messaging.send(message, app=app)
        delivery_ref.set({
            "contentType": content_type,
            "contentId": item.id,
            "sentAt": firestore.SERVER_TIMESTAMP,
            "fcmMessageId": message_id,
        })
        sent_count += 1
        print(f"Sent {content_type} notification for document {item.id}")

    print(f"{collection}: sent {sent_count}; skipped {skipped_count}.")
    return sent_count, skipped_count


def main():
    raw_credentials = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not raw_credentials:
        raise RuntimeError("GitHub secret FIREBASE_SERVICE_ACCOUNT_JSON is missing or empty.")

    service_account_info = json.loads(raw_credentials)
    app = firebase_admin.initialize_app(
        credentials.Certificate(service_account_info),
        {"projectId": PROJECT_ID},
    )
    db = firestore.client(app=app)

    total_sent = 0
    total_skipped = 0
    for collection, content_type, target_page in CONTENT_TYPES:
        sent, skipped = process_collection(
            db, app, collection, content_type, target_page
        )
        total_sent += sent
        total_skipped += skipped

    print(f"All content checks complete. Sent: {total_sent}; skipped: {total_skipped}.")


if __name__ == "__main__":
    main()

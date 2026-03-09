# Ebook Backend (Serverless AWS + Flutterwave)

Python 3.11 serverless backend for a simple ebook store.  
Implements preorders and purchases with Flutterwave, secure S3 download links, DynamoDB persistence, and SES emails.

---

## Stack Overview

- **Runtime**: AWS Lambda (Python 3.11)
- **Framework**: Serverless Framework
- **Payments**: Flutterwave (sandbox or live via env vars)
- **Storage**: DynamoDB (purchases + download tokens; newsletter subscribers in a separate table), S3 (ebook file)
- **Email**: Amazon SES

---

## Required Environment Variables

Set these before deploying (or via your AWS/Serverless environment):

- **`FLUTTERWAVE_SECRET_KEY`**: Flutterwave secret key
- **`FLUTTERWAVE_PUBLIC_KEY`**: Flutterwave public key
- **`FLUTTERWAVE_WEBHOOK_SECRET`**: Shared secret used to validate webhooks (`verif-hash`)
- **`S3_BUCKET_NAME`**: Bucket where ebooks are stored (expects `ebooks/<ebook_id>.pdf`)
- **`SES_EMAIL_SENDER`**: Verified SES sender email (e.g. `no-reply@example.com`)
- **`EBOOK_PRICE`** *(optional)*: Default price for the ebook (e.g. `10.0`)
- **`EBOOK_CURRENCY`** *(optional)*: Default currency (e.g. `USD`)
- **`FLUTTERWAVE_REDIRECT_URL`** *(optional)*: Frontend URL users are redirected to after payment

---

## Installation & Deployment

From the `ebook-backend` directory:

```bash
pip install -r requirements.txt

# Install Serverless (if not already)
npm install -g serverless

# Deploy to AWS (ensure AWS credentials and env vars are configured)
sls deploy
```

---

## Endpoints & Payloads

### 1. `POST /create-payment`

Create a Flutterwave checkout session and store a preorder in DynamoDB.

**Request (JSON body)**:

```json
{
  "email": "user@example.com",
  "ebook_id": "my-ebook-001",
  "amount": 10.0,
  "currency": "USD"
}
```

`amount` and `currency` are optional; defaults come from `EBOOK_PRICE` / `EBOOK_CURRENCY`.

**Response (200)**:

```json
{
  "checkout_url": "https://checkout.flutterwave.com/v3/...",
  "tx_ref": "ebook-my-ebook-001-1710000000"
}
```

Use `checkout_url` in your React frontend to redirect the user to Flutterwave.

---

### 2. `POST /flutterwave-webhook`

Flutterwave webhook endpoint.

- Flutterwave must be configured to POST here.
- Webhook is verified using the `verif-hash` header against `FLUTTERWAVE_WEBHOOK_SECRET`.

**Behavior**:

- Checks for successful payment.
- Marks the preorder as **paid** in DynamoDB.
- Generates a secure download token and stores it.
- Creates a short‑lived S3 signed URL.
- Sends:
  - Purchase confirmation email.
  - Download-link email.

**Response (success)**:

```json
{ "message": "ok" }
```

Your frontend typically does **not** call this directly; it’s for Flutterwave.

---

### 3. `GET /download`

Generate a secure, short-lived (5‑minute) S3 download URL for the ebook.

You can call it with either:

#### a) Token-based access

Query string:

```text
/download?token=<download_token>
```

**Response (200)**:

```json
{
  "download_url": "https://signed-s3-url.example.com/...",
  " // token may be marked as used server-side"
}
```

#### b) Email + ebook_id access

Query string:

```text
/download?email=user@example.com&ebook_id=my-ebook-001
```

Requires an existing **paid** purchase.  
On success creates a new download token, stores it, and returns:

```json
{
  "download_url": "https://signed-s3-url.example.com/...",
  "token": "<newly_created_token>"
}
```

---

### 4. `sendEmail` Lambda (no direct public route)

Utility Lambda to send specific SES emails.  
You can invoke it from other Lambdas, CloudWatch events, or manually.

**Payload (examples)**:

- **Preorder confirmation**:

  ```json
  {
    "type": "preorder_confirmation",
    "email": "user@example.com",
    "ebook_id": "my-ebook-001"
  }
  ```

- **Purchase confirmation**:

  ```json
  {
    "type": "purchase_confirmation",
    "email": "user@example.com",
    "ebook_id": "my-ebook-001"
  }
  ```

- **Download link**:

  ```json
  {
    "type": "download_link",
    "email": "user@example.com",
    "ebook_id": "my-ebook-001",
    "download_url": "https://signed-s3-url.example.com/..."
  }
  ```

- **Preorder release notification**:

  ```json
  {
    "type": "preorder_release",
    "email": "user@example.com",
    "ebook_id": "my-ebook-001",
    "download_url": "https://signed-s3-url.example.com/..."
  }
  ```

**Response (200)**:

```json
{
  "message": "Email sent",
  "ses_message_id": "..."
}
```

---

### 5. `POST /admin/release-preorders`

Admin-only endpoint (protected with IAM in `serverless.yml`) to release all paid preorders.

**Behavior**:

- Scans DynamoDB for paid purchases without `download_released = true`.
- For each:
  - Creates a download token.
  - Generates a signed S3 URL.
  - Sends a preorder release email with a secure download link.
  - Marks the purchase as `download_released = true`.

**Response (200)**:

```json
{
  "processed_count": 3,
  "processed": [
    { "email": "user1@example.com", "ebook_id": "my-ebook-001" },
    { "email": "user2@example.com", "ebook_id": "my-ebook-001" }
  ]
}
```

---

### 6. `POST /newsletter/subscribe`

Public endpoint to subscribe an email to the newsletter. Stored in the **newsletter_subscribers** DynamoDB table. The subscriber is automatically sent a **confirmation email** (“You're subscribed to our newsletter”).

**Request (JSON body)**:

```json
{
  "email": "user@example.com"
}
```

**Response (200)**:

```json
{
  "message": "Subscribed successfully",
  "email": "user@example.com"
}
```

---

### 7. `POST /admin/newsletter`

Admin-only endpoint (IAM auth) to add one or more emails to the newsletter list.

**Request (single email)**:

```json
{
  "email": "someone@example.com"
}
```

**Request (multiple emails)**:

```json
{
  "emails": ["a@example.com", "b@example.com"]
}
```

**Response (200)**:

```json
{
  "message": "Newsletter list updated",
  "added": ["a@example.com", "b@example.com"],
  "count": 2
}
```

Each added address receives the same subscription confirmation email. **Newsletter auto-add**: Users who preorder (via `POST /create-payment`) or complete a purchase (via Flutterwave webhook) are automatically added to the newsletter table with `source` set to `preorder` or `purchase` respectively.

---

### 8. `POST /admin/newsletter/broadcast`

Admin-only endpoint (IAM auth) to send an email to **all** newsletter subscribers. Use for announcements, updates, or campaigns.

**Request (JSON body)**:

```json
{
  "subject": "Monthly update from Ebook Store",
  "body": "Hi,\n\nHere is our latest news...\n\nBest regards,\nEbook Store"
}
```

Optional HTML version:

```json
{
  "subject": "Monthly update",
  "body": "Plain text fallback...",
  "body_html": "<p>Hi,</p><p>Here is our latest news...</p>"
}
```

**Response (200)**:

```json
{
  "message": "Broadcast completed",
  "sent_count": 42,
  "failed_count": 0,
  "sent": ["a@example.com", "b@example.com", "..."],
  "failed": []
}
```

---

## Notes for the React Frontend

- All HTTP Lambdas return **JSON** responses suitable for consumption via `fetch`/`axios`.
- Typical user flow:
  1. Call `POST /create-payment` with email + ebook ID.
  2. Redirect to `checkout_url` from the response.
  3. Flutterwave calls `/flutterwave-webhook` after payment.
  4. User receives email with secure download link.
  5. Preorders and purchasers are automatically added to the newsletter list.
  6. Optional: frontend “Download” button can call `GET /download` with email + ebook_id or a provided token.
  7. Newsletter signup: call `POST /newsletter/subscribe` with `{ "email": "..." }`.

---

## Security Considerations

- Download tokens:
  - Are cryptographically secure.
  - Expire after **24 hours** (enforced in `utils/security.py` and DynamoDB).
  - Can be marked as one‑time use.
- Download URLs:
  - S3 presigned URLs are short-lived (default **5 minutes**).
- Secrets:
  - All sensitive values are read from environment variables defined in `serverless.yml`.


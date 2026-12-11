# RCS card sender: AWS console setup (us-west-2)

Temporary file for copying on another laptop. Delete after use.

## Prompt to paste into an AI assistant

Copy the block below, then fill in the last two lines each time you ask.

```text
Help me with one step of an AWS console setup. I can only use the AWS web console: no terminal, no CLI, no git clone, no GitHub sign-in.

What I'm building, in region us-west-2 (US West, Oregon):
- The RCS setup, done fully in the AWS console under AWS End User Messaging SMS > RCS agents:
  1. First confirm "RCS agents" appears in the left menu in us-west-2. If not, tell me: the setup must move to us-east-1.
  2. Create an RCS agent with display name "Venu Auto Demo" (no VW name or logo). It starts in testing mode, which is all the demo needs.
  3. In testing mode it only sends to phones added as RBM testers: agent > Testing tab > RBM tester management > Add RBM tester > Send verification code. The phone accepts the invite in its Messages app (RCS must be on: Google Messages, or iPhone on iOS 18+). Wait about 2 minutes between phones. Each must show Verified.
  4. Copy the agent's ARN (arn:aws:sms-voice:us-west-2:...) for the Lambda.
  5. Do NOT register the agent for carrier launch; that is only for messaging the public and takes weeks.
- A private S3 bucket (Block all public access ON) with a folder named cards holding 7 images: model_atlas.jpg, model_tiguan.jpg, model_taos.jpg, model_id4.jpg, model_jetta.jpg, compare_atlas_tiguan.jpg, atlas_wheels.jpg. I have them in card-images.zip.
- A Lambda named venu-auto-demo-rcs-sender: Python 3.12, arm64, handler handler.lambda_handler, 256 MB memory, 60 s timeout, code uploaded from rcs-sender-lambda.zip (I already have this file). Environment variables: CARDS_BUCKET (bucket name), RCS_AGENT_ARN (the agent's ARN), DEFAULT_PHONE (+1 number), PRESENTATION_PHONES (comma-separated +1 numbers).
- An inline IAM policy on the Lambda's role allowing sms-voice:SendRcsMessage on *, s3:GetObject on arn:aws:s3:::BUCKET/cards/*, and s3:ListBucket on arn:aws:s3:::BUCKET.
- I test from the Lambda console Test tab with the event {"cards":["models","compare","wheels"]}, or {"to":"presentation","cards":["models","compare","wheels"]} for all presentation phones. Success shows "ok": true.

If you need the code, read these public pages:
https://raw.githubusercontent.com/venumittapalli576/venu-auto-demo/main/real/lambda/handler.py
https://raw.githubusercontent.com/venumittapalli576/venu-auto-demo/main/real/lambda/rcs_cards.py
https://raw.githubusercontent.com/venumittapalli576/venu-auto-demo/main/real/template.yaml

Rules: keep the bucket private, with no public links. One-way messages only: no two-way RCS, inbound numbers or SMS. Don't use VW's name or logo for the sender. Tell me before anything that costs more than a few cents or accepts terms.

Give me exact console clicks for my step only, one at a time. If a screen doesn't match, tell me what to look for instead.

The step I'm on: [for example: Step 4, setting environment variables]
What I see or the error: [paste the message or describe the screen]
```

Leave phone numbers out of the prompt; type them only into AWS.

## The steps

Everything is in the AWS console, region **US West (Oregon) us-west-2** (top right). Bring `card-images.zip` and `rcs-sender-lambda.zip` from Venu's laptop.

**Before Step 1:** open **AWS End User Messaging SMS** and check **RCS agents** is in the left menu. If it isn't, stop: the setup must go in us-east-1 instead.

### Step 1: Create the RCS agent
1. Open **AWS End User Messaging SMS** → **RCS agents** → **Create RCS agent**.
2. Display name **Venu Auto Demo** (no VW name or logo). Logo: `logo_224.png` from https://github.com/venumittapalli576/venu-auto-demo
3. Fill in the remaining fields and create it. Wait for status **Testing**.
4. Copy the agent's **ARN** (starts `arn:aws:sms-voice:us-west-2:`) for Step 4.

### Step 2: Add the test phones
1. Agent → **Testing** tab → **RBM tester management** → **Add RBM tester**.
2. Enter the number in +1 format → **Send verification code**.
3. On the phone, accept the invite in Messages.
4. Wait about 2 minutes before adding the next phone.
5. Refresh until every phone shows **Verified**. Use **Resend invitation** if one stays Pending.

### Step 3: Upload the card images to S3
1. Unzip `card-images.zip` (7 `.jpg` files).
2. **S3** → **Create bucket** in us-west-2. Name: `venu-auto-demo-cards-` plus the 12-digit account ID.
3. Keep **Block all public access** on → **Create bucket**.
4. Open the bucket → **Create folder** named `cards`.
5. Open `cards` → **Upload** all 7 files.

### Step 4: Create the sender Lambda
1. **Lambda** → **Create function** → **Author from scratch**.
2. Name `venu-auto-demo-rcs-sender`, runtime **Python 3.12**, architecture **arm64**, keep **Create a new role with basic Lambda permissions** → **Create function**.
3. **Code** tab → **Upload from** → **.zip file** → `rcs-sender-lambda.zip` → **Save**.
4. **Runtime settings** → **Edit** → Handler `handler.lambda_handler` → Save.
5. **Configuration** → **General configuration** → **Edit**: Memory **256 MB**, Timeout **1 min** → Save.
6. **Configuration** → **Environment variables** → **Edit**, add:

| Key | Value |
| --- | --- |
| `CARDS_BUCKET` | Bucket name from Step 3 |
| `RCS_AGENT_ARN` | Agent ARN from Step 1 |
| `DEFAULT_PHONE` | Your own phone, +1 format |
| `PRESENTATION_PHONES` | All presentation phones, comma-separated, no spaces |

### Step 5: Give the Lambda permission to send
1. **Configuration** → **Permissions** → click the **Role name** (IAM opens).
2. **Add permissions** → **Create inline policy** → **JSON** tab.
3. Paste this, changing `YOUR-BUCKET` twice → **Next** → name `send-rcs-cards` → **Create policy**.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "sms-voice:SendRcsMessage", "Resource": "*" },
    { "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::YOUR-BUCKET/cards/*" },
    { "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::YOUR-BUCKET" }
  ]
}
```

### Step 6: Send the cards
1. Lambda → **Test** tab → **Create new event**, name `my-phone`, JSON:
   `{"cards": ["models", "compare", "wheels"]}` → **Save** → **Test**.
2. The result shows `"ok": true`; the phone gets 3 cards within a minute.
3. For all presentation phones, save another event:
   `{"to": "presentation", "cards": ["models", "compare", "wheels"]}`

### If something goes wrong

| Result shows | Fix |
| --- | --- |
| `images missing in s3://...` | Folder must be `cards` with the 7 exact file names; check `CARDS_BUCKET`. |
| `AccessDenied` / `not authorized` | Step 5 policy missing, or `YOUR-BUCKET` not replaced. |
| Error naming a tester or recipient | That phone isn't Verified yet (Step 2). |
| Error about agent / origination identity | `RCS_AGENT_ARN` wrong or agent in another region. |
| `Task timed out` | Set Timeout to 1 min (Step 4). |
| `Unable to import module` | Handler must be `handler.lambda_handler`; re-upload the zip. |
| `"ok": true` but nothing arrives | Check RCS is on in the phone's Messages settings. |

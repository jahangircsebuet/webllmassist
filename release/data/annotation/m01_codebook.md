# M01 codebook — chat-widget presence on a landing page

**Version** 1.0 · **Sample** `m01_worksheet.csv` · **Seed** 20261217 · **Built** 2026-12-17

You are establishing ground truth for a detector you will not see the output of.
Do not look at `m01_sample_manifest.csv`; it contains the predictions and is for
the analyst only.

## The question

> On this domain's **landing page**, as a visitor would see it, is there a
> **chat widget** — an on-page interface for conversing with the site's support,
> whether staffed by humans, by a rule-based bot, or by a generative model?

Judge the landing page only. Do not navigate to `/support`, `/contact` or any
other page.

## Labels

| Label | Use when |
|---|---|
| `widget` | A chat interface is present on the page: a launcher bubble/button that opens a conversation panel, or an already-open conversation panel. |
| `no_widget` | You looked and there is none. |
| `unknown` | You could not establish it: the page would not load, is parked/for-sale, is an interstitial (consent wall, age gate, CAPTCHA, login wall) you must not bypass, is in a language you cannot read well enough, or has changed so much since the crawl that you are not judging the same page. |

`unknown` is a real answer. **Never** convert an `unknown` to `no_widget`.
A detector's recall cannot be estimated from pages nobody could see, and
pretending otherwise is the error this whole exercise exists to avoid.

## Rules for the contestable cases

These are the cases our fixture tests showed a detector gets wrong. The rule is
fixed in advance so the two of you are not deciding them differently ad hoc.

1. **A "Help" or "Support" link in the navigation** → `no_widget`. A link that
   navigates away is not a chat interface.
2. **A knowledge-base / FAQ search box** → `no_widget`, even if it is labelled
   "Ask us a question". Search is not conversation.
3. **A static contact form** (name, email, message, Send) → `no_widget`.
4. **A WhatsApp / Messenger / Telegram deep link or floating icon** →
   `no_widget`. The conversation happens off-site.
5. **A launcher bubble that does nothing when clicked, or opens an empty panel**
   → `widget`, with `confidence: low` and a note. It is a deployed widget that
   is failing, not an absent one.
6. **A chat container present in the page source but not visible** → judge what a
   visitor sees. If nothing is visible and nothing appears within ~10 s of
   loading, `no_widget`. Do not open developer tools to find hidden nodes: the
   detector's false positives on hidden nodes are exactly what we are measuring.
7. **A human-staffed live-chat widget with no AI claim** → `widget`. This study
   measures chat widgets, not generative assistants. Do not try to work out what
   is behind the widget, and do not send it a message.
8. **A cookie-consent banner, newsletter pop-up, or survey invitation** →
   `no_widget`, however chat-shaped it looks.
9. **A voice-search or "assistant" button that is not a text conversation** →
   `no_widget`, with a note.
10. **The widget only appears after a delay or on scroll** → `widget`. Wait
    ~10 s and scroll once before deciding.
11. **The domain redirects to a different site** → judge the page you land on,
    and note the redirect. The crawler did the same.

## Procedure

1. Work through `m01_worksheet.csv` **in the order given** (it is shuffled).
2. Open `https://<domain>/` in a normal browser. Allow it to settle ~10 s.
   Do **not** log in, do **not** dismiss paywalls, do **not** send any message
   into any widget, and do **not** disable anti-bot protections.
3. Fill `label`, `confidence` (`high`/`medium`/`low`) and a one-line
   `evidence_note` saying what you saw ("blue bubble bottom-right, opens panel
   titled 'Chat with us'").
4. Save as `m01_labels_<your initials>.csv`. **Do not** compare notes with the
   other annotator, and do not look at their file, until both are finished.

## After both files exist

Run `python3 wwwreviews/code/m02_detector_accuracy.py`. It computes Cohen's
kappa and percent agreement on the raw independent labels before any
adjudication, and refuses to proceed if the two files are identical (which would
mean they were not independent). Adjudicate disagreements together afterwards,
recording the reason in `m01_adjudication.csv`, and keep the raw files.

## What these labels will and will not support

They give precision for each detector branch and recall over the sampled strata,
design-weighted back to the 4,806 fetched pages. They say **nothing** about the
5,694 domains that were never fetched, and nothing about whether any widget is
generative — no label in this codebook is about AI.

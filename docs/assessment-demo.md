# Assessment demo checklist

## Before recording

- Deploy the backend and frontend and copy their URLs.
- Configure the Meta test number and recipient, verified Postmark sender, and OneSignal web app.
- Link the demo user's email, phone and browser in Account settings.
- Create Login and Logout templates for all three channels. Publish and sync WhatsApp until approved.
- Send a test from each cell and confirm receipt on the phone, in the inbox and in the browser.

## Narrated walkthrough

1. Open the frontend and sign in as the administrator.
2. Open Notification settings. Explain that rows are triggers and columns are delivery channels.
3. Create or edit a template. Show a variable mapping and save it. For WhatsApp, show Publish and Sync.
4. Toggle a channel off and back on. Use Test and show the received message.
5. Sign out and sign in as the linked demo user. Show the Login notifications arriving on all three channels.
6. Sign out to fire Logout. Show the different Logout messages on all three channels.
7. Record the screen and voice. Upload the recording to an unlisted or public location and verify the link opens.

## Short answers

- A trigger is an event that starts a notification. Examples include login, logout and an order being placed. Order placement would need a website integration.
- The channels are WhatsApp, email and Web Push.
- The admin panel keeps templates and channel settings in one place. The backend communicates with the providers.
- Web Push delivers browser notifications after the visitor grants permission and subscribes.

## Submission

- GitHub repository
- Render backend URL
- Vercel frontend URL
- Narrated video link

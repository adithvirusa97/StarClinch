const appId = import.meta.env.VITE_ONESIGNAL_APP_ID;
let initialization;

export const pushConfigured = Boolean(appId);

export function getOneSignal() {
  if (!appId) return Promise.reject(new Error("OneSignal app ID is not configured."));
  if (!initialization) {
    initialization = new Promise((resolve, reject) => {
      window.OneSignalDeferred = window.OneSignalDeferred || [];
      const timeout = window.setTimeout(() => reject(new Error("OneSignal took too long to initialize.")), 20000);
      window.OneSignalDeferred.push(async (sdk) => {
        try {
          await sdk.init({
            appId,
            allowLocalhostAsSecureOrigin: ["localhost", "127.0.0.1"].includes(window.location.hostname),
          });
          window.clearTimeout(timeout);
          resolve(sdk);
        } catch (error) {
          window.clearTimeout(timeout);
          reject(error);
        }
      });
      const script = document.createElement("script");
      script.src = "https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js";
      script.defer = true;
      script.onerror = () => {
        window.clearTimeout(timeout);
        reject(new Error("Could not load OneSignal. Check your connection."));
      };
      document.head.appendChild(script);
    }).catch((error) => {
      initialization = undefined;
      throw error;
    });
  }
  return initialization;
}

export function browserSubscription(sdk) {
  return {
    supported: sdk.Notifications.isPushSupported(),
    permission: "Notification" in window ? Notification.permission : "denied",
    id: sdk.User.PushSubscription.id || "",
    optedIn: sdk.User.PushSubscription.optedIn,
  };
}

export async function enableBrowserPush(sdk) {
  if (!sdk.Notifications.isPushSupported()) throw new Error("This browser does not support web push.");
  if (Notification.permission === "denied") throw new Error("Allow notifications in your browser site settings first.");
  if (Notification.permission !== "granted") await sdk.Notifications.requestPermission();
  if (Notification.permission !== "granted") throw new Error("Browser notification permission was not granted.");
  if (!sdk.User.PushSubscription.optedIn) await sdk.User.PushSubscription.optIn();
  // The subscription ID can arrive after permission is granted.
  for (let attempt = 0; attempt < 40; attempt++) {
    const subscription = browserSubscription(sdk);
    if (subscription.id && subscription.optedIn) return subscription.id;
    await new Promise((resolve) => window.setTimeout(resolve, 500));
  }
  throw new Error("The browser subscription is not ready yet. Please try again.");
}

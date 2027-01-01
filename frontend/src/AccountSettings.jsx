import React, { useEffect, useState } from "react";
import { api } from "./api";
import { Icon } from "./Icons";
import { browserSubscription, enableBrowserPush, getOneSignal, pushConfigured } from "./onesignal";

export function AccountSettings({ token }) {
  const [profile, setProfile] = useState(null);
  const [contact, setContact] = useState({ email: "", phone: "" });
  const [sdk, setSdk] = useState(null);
  const [browser, setBrowser] = useState(null);
  const [pushError, setPushError] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [copyStatus, setCopyStatus] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api("/auth/profile/", { token }).then((data) => {
      if (active) {
        setProfile(data);
        setContact({ email: data.email || "", phone: data.phone || "" });
      }
    }).catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [token]);

  useEffect(() => {
    if (!pushConfigured) return;
    let active = true;
    getOneSignal().then((instance) => { if (active) setSdk(() => instance); })
      .catch((err) => { if (active) setPushError(err.message); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!sdk) return;
    const update = () => setBrowser(browserSubscription(sdk));
    update();
    sdk.User.PushSubscription.addEventListener("change", update);
    return () => sdk.User.PushSubscription.removeEventListener("change", update);
  }, [sdk]);

  async function saveContact(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api("/auth/profile/", { token, method: "PATCH", body: contact });
      setProfile(result);
      setNotice("Contact details saved.");
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function linkBrowser() {
    setBusy(true);
    setPushError("");
    setNotice("");
    try {
      const id = await enableBrowserPush(sdk);
      const result = await api("/auth/profile/", {
        token, method: "PATCH", body: { push_subscription_id: id },
      });
      setProfile(result);
      setBrowser(browserSubscription(sdk));
      setNotice("This browser is linked to your account.");
    } catch (err) { setPushError(err.message); }
    finally { setBusy(false); }
  }

  async function unlinkBrowser() {
    setBusy(true);
    setPushError("");
    setNotice("");
    try {
      const result = await api("/auth/profile/", {
        token, method: "PATCH", body: { push_subscription_id: null },
      });
      setProfile(result);
      setNotice("Browser subscription unlinked from your account.");
    } catch (err) { setPushError(err.message); }
    finally { setBusy(false); }
  }

  const linkedHere = Boolean(browser?.id && browser.optedIn && profile?.push_subscription_id === browser.id);

  async function copySubscription() {
    try {
      await navigator.clipboard.writeText(profile.push_subscription_id);
      setCopyStatus("Subscription ID copied.");
    } catch {
      setCopyStatus("Select the ID and copy it manually.");
    }
  }

  return <>
    <span className="eyebrow">ACCOUNT</span>
    <h1>Contact &amp; push settings</h1>
    <p className="lead">Manage where notifications are sent to your account.</p>
    {error && <div className="message error" role="alert">{error}</div>}
    {notice && <div className="message success" role="status">{notice}</div>}
    <section className="panel account-panel">
      <div className="account-panel-heading"><span className="stat-icon"><Icon name="user" /></span>
        <div><h2>Contact details</h2><p>Used for email and WhatsApp notifications.</p></div></div>
      <form className="dialog-form" onSubmit={saveContact}>
        <label htmlFor="profile-email">Email address</label>
        <input id="profile-email" type="email" value={contact.email} disabled={!profile || busy}
          onChange={(e) => setContact({ ...contact, email: e.target.value })} />
        <label htmlFor="profile-phone">WhatsApp phone number</label>
        <input id="profile-phone" type="tel" placeholder="+15551234567" value={contact.phone}
          disabled={!profile || busy} onChange={(e) => setContact({ ...contact, phone: e.target.value })} />
        <small className="field-hint">Use the international format, including the country code.</small>
        <button className="primary-button compact" disabled={!profile || busy}>Save contact details</button>
      </form>
    </section>
    <section className="panel account-panel">
      <div className="account-panel-heading"><span className="stat-icon"><Icon name="monitor" /></span>
        <div><h2>Browser notifications</h2><p>Subscribe this browser to Web Push through OneSignal.</p></div></div>
      {!pushConfigured ? <p>Set VITE_ONESIGNAL_APP_ID to enable browser subscription.</p>
        : !browser ? <p>{pushError ? "OneSignal is unavailable." : "Loading browser settings…"}</p>
        : !browser.supported ? <p>This browser does not support web push.</p>
        : <>
          <div className="push-status">
            <span className={`badge ${linkedHere ? "badge-on" : ""}`}>
              {linkedHere ? "Linked to this account" : profile?.push_subscription_id ? "Another browser linked" : "Not linked"}
            </span>
            <span className="badge">Permission: {browser.permission}</span>
          </div>
          <div className="dialog-actions account-actions">
            {!linkedHere && <button className="primary-button compact" disabled={!profile || busy} onClick={linkBrowser}>
              {browser.optedIn && browser.id ? "Link this browser" : "Enable & link browser"}
            </button>}
          </div>
          <small className="field-hint">An account can link one browser at a time. Unlink it before switching accounts on a shared browser.</small>
        </>}
      <div className="subscription-details dialog-form">
        <label htmlFor="push-subscription-id">OneSignal browser subscription ID</label>
        <input id="push-subscription-id" readOnly value={profile?.push_subscription_id || ""}
          placeholder="Link a browser to get an ID" onFocus={(event) => event.target.select()} />
        {profile?.push_subscription_id && <button type="button" className="secondary-button account-unlink"
          onClick={copySubscription}>Copy ID</button>}
        {copyStatus && <small className="field-hint" role="status">{copyStatus}</small>}
      </div>
      {profile?.push_subscription_id && <button className="secondary-button account-unlink" disabled={busy} onClick={unlinkBrowser}>
        Unlink account
      </button>}
      {pushError && <div className="message error" role="alert">{pushError}</div>}
    </section>
  </>;
}

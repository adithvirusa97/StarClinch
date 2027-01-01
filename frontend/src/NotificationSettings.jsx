import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Icon } from "./Icons";

export const channels = [
  { key: "whatsapp", name: "WhatsApp", icon: "chat" },
  { key: "email", name: "Email", icon: "mail" },
  { key: "web_push", name: "Web Push", icon: "monitor" },
];

const sources = ["username", "email", "phone", "trigger_name"];
const placeholderPattern = /{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}/g;

function Modal({ title, subtitle, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => { if (dialog.open) dialog.close(); };
  }, []);
  return <dialog ref={ref} className="settings-dialog" onCancel={(event) => {
    event.preventDefault();
    onClose();
  }} aria-labelledby="dialog-title">
    <div className="dialog-heading">
      <div><h2 id="dialog-title">{title}</h2><p>{subtitle}</p></div>
      <button type="button" className="close-button" aria-label="Close dialog" onClick={onClose}>×</button>
    </div>
    {children}
  </dialog>;
}

function TemplateEditor({ token, trigger, channel, template, onClose, onSaved }) {
  const [form, setForm] = useState({
    subject: template?.subject || "", body: template?.body || "",
    enabled: template?.enabled || false, whatsapp_language: template?.whatsapp_language || "en_US",
  });
  const [mapping, setMapping] = useState(template?.variable_mapping || {});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const channelName = channels.find((item) => item.key === channel).name;
  const keys = [...new Set([...((channel === "whatsapp" ? "" : form.subject) + "\n" + form.body)
    .matchAll(placeholderPattern)].map((match) => match[1]))];

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const variable_mapping = Object.fromEntries(keys.map((key) => [key, mapping[key] || "username"]));
    const approvalUnchanged = template?.whatsapp_status === "APPROVED"
      && template.body === form.body && template.whatsapp_language === form.whatsapp_language
      && JSON.stringify(template.variable_mapping) === JSON.stringify(variable_mapping);
    const body = {
      ...form, subject: channel === "whatsapp" ? "" : form.subject,
      enabled: channel === "whatsapp" && !approvalUnchanged ? false : form.enabled,
      trigger: trigger.id, channel, variable_mapping,
    };
    try {
      const result = await api(template ? `/templates/${template.id}/` : "/templates/", {
        token, method: template ? "PATCH" : "POST", body,
      });
      onSaved(result);
      onClose();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <Modal title={`${template ? "Edit" : "Create"} ${channelName} template`}
    subtitle={trigger.name} onClose={() => { if (!busy) onClose(); }}>
    <form className="dialog-form" onSubmit={save}>
      {channel !== "whatsapp" && <>
        <label htmlFor="template-subject">{channel === "email" ? "Subject" : "Notification title"}</label>
        <input id="template-subject" maxLength={200} value={form.subject}
          onChange={(e) => setForm({ ...form, subject: e.target.value })} required />
      </>}
      <label htmlFor="template-body">Message body</label>
      <textarea id="template-body" rows={5} required placeholder="Hello {{name}}"
        value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
      <small className="field-hint">Use placeholders such as {"{{name}}"} to insert user details.</small>
      {keys.length > 0 && <fieldset className="mapping-fields">
        <legend>Variable mappings</legend>
        {keys.map((key) => <label className="mapping-row" key={key}>
          <span>{`{{${key}}}`}</span>
          <select value={mapping[key] || "username"} onChange={(e) => setMapping({ ...mapping, [key]: e.target.value })}>
            {sources.map((source) => <option key={source} value={source}>{source}</option>)}
          </select>
        </label>)}
      </fieldset>}
      {channel === "whatsapp" && <>
        <label htmlFor="template-language">Meta language code</label>
        <input id="template-language" required value={form.whatsapp_language}
          onChange={(e) => setForm({ ...form, whatsapp_language: e.target.value })} />
        <small className="field-hint">Changing the body, mappings or language resets WhatsApp approval.</small>
      </>}
      <label className="check-row"><input type="checkbox" checked={form.enabled}
        disabled={channel === "whatsapp" && template?.whatsapp_status !== "APPROVED"}
        onChange={(e) => setForm({ ...form, enabled: e.target.checked })} /> Enable this channel</label>
      {channel === "whatsapp" && <small className="field-hint">Enable after Meta approves the published template.</small>}
      {error && <div className="message error" role="alert">{error}</div>}
      <div className="dialog-actions">
        <button type="button" className="secondary-button" onClick={onClose} disabled={busy}>Cancel</button>
        <button type="submit" className="primary-button compact" disabled={busy}>{busy ? "Saving…" : "Save template"}</button>
      </div>
    </form>
  </Modal>;
}

function TestSend({ token, template, onClose }) {
  const required = { whatsapp: "phone", email: "email", web_push: "push_subscription_id" }[template.channel];
  const needed = new Set([required, ...Object.values(template.variable_mapping)]);
  needed.delete("trigger_name");
  const labels = { username: "Username for variables", email: "Recipient email", phone: "Phone in E.164 format",
    push_subscription_id: "OneSignal browser subscription ID" };
  const [form, setForm] = useState({});
  const [linkedPush, setLinkedPush] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (template.channel !== "web_push") return;
    let active = true;
    api("/auth/profile/", { token }).then((profile) => {
      if (!active || !profile.push_subscription_id) return;
      setLinkedPush(true);
      setForm((current) => ({ ...current, push_subscription_id: current.push_subscription_id || profile.push_subscription_id }));
    }).catch(() => {});
    return () => { active = false; };
  }, [template.channel, token]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await api(`/templates/${template.id}/test-send/`, { token, method: "POST", body: form });
      setSuccess("The provider accepted the test message. Check the destination for receipt.");
    } catch (err) {
      setError(err.message);
    } finally { setBusy(false); }
  }

  return <Modal title="Test send" subtitle="Send a message using the selected template."
    onClose={() => { if (!busy) onClose(); }}>
    <form className="dialog-form" onSubmit={submit}>
      {[...needed].map((field) => <React.Fragment key={field}>
        <label htmlFor={`test-${field}`}>{labels[field]}</label>
        <input id={`test-${field}`} type={field === "email" ? "email" : "text"}
          required={field === required || field === "phone"} placeholder={field === "phone" ? "+15551234567" : ""}
          value={form[field] || ""} onChange={(e) => setForm({ ...form, [field]: e.target.value })} />
      </React.Fragment>)}
      {template.channel === "web_push" && <small className="field-hint">{linkedPush
        ? "Your linked account subscription was filled in. You can replace it to test another browser."
        : "Link your browser in Account settings to fill this ID automatically, or enter a subscription ID."}</small>}
      {error && <div className="message error" role="alert">{error}</div>}
      {success && <div className="message success" role="status">{success}</div>}
      <div className="dialog-actions">
        <button type="button" className="secondary-button" onClick={onClose} disabled={busy}>Close</button>
        <button className="primary-button compact" disabled={busy}>{busy ? "Sending…" : "Send test"}</button>
      </div>
    </form>
  </Modal>;
}

function DeleteTemplate({ token, template, onClose, onDeleted }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await api(`/templates/${template.id}/`, { token, method: "DELETE" });
      onDeleted(template.id);
      onClose();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  const channel = channels.find((item) => item.key === template.channel).name;
  return <Modal title={`Delete ${channel} template?`}
    subtitle="This permanently removes the local template. Published Meta templates remain in your Meta account."
    onClose={() => { if (!busy) onClose(); }}>
    {error && <div className="message error" role="alert">{error}</div>}
    <div className="dialog-actions">
      <button className="secondary-button" onClick={onClose} disabled={busy}>Cancel</button>
      <button className="secondary-button danger-button" onClick={remove} disabled={busy}>
        {busy ? "Deleting…" : "Delete template"}</button>
    </div>
  </Modal>;
}

function DeleteTrigger({ token, trigger, templateCount, onClose, onDeleted }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      await api(`/triggers/${trigger.id}/`, { token, method: "DELETE" });
      onDeleted(trigger.id);
      onClose();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <Modal title="Delete trigger?" subtitle={`Permanently delete ${trigger.name} and its ${templateCount} associated template(s)? Published Meta templates remain in Meta.`}
    onClose={() => { if (!busy) onClose(); }}>
    {error && <div className="message error" role="alert">{error}</div>}
    <div className="dialog-actions">
      <button className="secondary-button" onClick={onClose} disabled={busy}>Cancel</button>
      <button className="secondary-button danger-button" onClick={remove} disabled={busy}>
        {busy ? "Deleting…" : "Delete trigger"}</button>
    </div>
  </Modal>;
}

function CreateTrigger({ token, onClose, onSaved }) {
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugEdited, setSlugEdited] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await api("/triggers/", { token, method: "POST", body: { name, slug } });
      onSaved(result);
      onClose();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <Modal title="Create trigger" subtitle="Add a row to the notification matrix."
    onClose={() => { if (!busy) onClose(); }}>
    <form className="dialog-form" onSubmit={submit}>
      <label htmlFor="trigger-name">Name</label>
      <input id="trigger-name" required maxLength={120} value={name} onChange={(e) => {
        setName(e.target.value);
        if (!slugEdited) setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 80));
      }} />
      <label htmlFor="trigger-slug">Event slug</label>
      <input id="trigger-slug" required maxLength={80} pattern="[a-zA-Z0-9_-]+" value={slug}
        onChange={(e) => { setSlugEdited(true); setSlug(e.target.value); }} />
      <small className="field-hint">Website code must call this slug to fire the trigger.</small>
      {error && <div className="message error" role="alert">{error}</div>}
      <div className="dialog-actions">
        <button type="button" className="secondary-button" onClick={onClose} disabled={busy}>Cancel</button>
        <button className="primary-button compact" disabled={busy}>{busy ? "Creating…" : "Create trigger"}</button>
      </div>
    </form>
  </Modal>;
}

export function NotificationSettings({ token, triggers, templates, onTemplateSaved, onTriggerSaved, onTemplateDeleted, onTriggerDeleted }) {
  const [modal, setModal] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function runAction(template, action) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = action === "toggle"
        ? await api(`/templates/${template.id}/`, { token, method: "PATCH", body: { enabled: !template.enabled } })
        : await api(`/templates/${template.id}/${action}-whatsapp/`, { token, method: "POST" });
      onTemplateSaved(result);
      setNotice(action === "toggle" ? "Channel status updated." : `WhatsApp status: ${result.whatsapp_status}.`);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <>
    <div className="settings-title-row">
      <div><span className="eyebrow">ADMINISTRATION</span><h1>Notification settings</h1>
        <p className="lead">Manage templates by trigger and channel.</p></div>
      <button className="primary-button compact" onClick={() => setModal({ type: "trigger" })}>+ Add trigger</button>
    </div>
    {error && <div className="message error" role="alert">{error}</div>}
    {notice && <div className="message success" role="status">{notice}</div>}
    <div className="panel table-wrap settings-table"><table>
      <thead><tr><th>Trigger</th>{channels.map((channel) => <th key={channel.key}>
        <span className="channel-heading"><Icon name={channel.icon} size={17} /> {channel.name}</span>
      </th>)}</tr></thead>
      <tbody>{triggers.map((trigger) => <tr key={trigger.id}>
        <th><strong>{trigger.name}</strong><small className="trigger-slug">{trigger.slug}</small>
          <div className="cell-actions trigger-actions"><button className="delete-action"
            onClick={() => setModal({ type: "delete-trigger", trigger })}>Delete trigger</button></div></th>
        {channels.map((channel) => {
          const template = templates.find((item) => item.trigger === trigger.id && item.channel === channel.key);
          return <td key={channel.key}><div className="cell-controls">
            {template ? <>
              <label className="toggle-label"><input type="checkbox" checked={template.enabled}
                disabled={busy || (channel.key === "whatsapp" && template.whatsapp_status !== "APPROVED" && !template.enabled)}
                onChange={() => runAction(template, "toggle")} /> {template.enabled ? "Enabled" : "Disabled"}</label>
              {channel.key === "whatsapp" && <span className="badge">Meta: {template.whatsapp_status}</span>}
              <div className="cell-actions">
                <button onClick={() => setModal({ type: "edit", trigger, channel: channel.key, template })}>Edit</button>
                <button onClick={() => setModal({ type: "test", template })}>Test</button>
                <button className="delete-action" onClick={() => setModal({ type: "delete", template })}>Delete</button>
                {channel.key === "whatsapp" && <button disabled={busy}
                  onClick={() => runAction(template, template.whatsapp_template_name ? "sync" : "publish")}>
                  {template.whatsapp_template_name ? "Sync" : "Publish"}</button>}
              </div>
            </> : <button className="create-cell" onClick={() => setModal({ type: "edit", trigger, channel: channel.key })}>
              + Create template
            </button>}
          </div></td>;
        })}
      </tr>)}</tbody>
    </table></div>
    {modal?.type === "edit" && <TemplateEditor token={token} trigger={modal.trigger} channel={modal.channel}
      template={modal.template} onClose={() => setModal(null)} onSaved={onTemplateSaved} />}
    {modal?.type === "test" && <TestSend token={token} template={modal.template} onClose={() => setModal(null)} />}
    {modal?.type === "delete" && <DeleteTemplate token={token} template={modal.template}
      onClose={() => setModal(null)} onDeleted={(id) => { onTemplateDeleted(id); setNotice("Template deleted."); }} />}
    {modal?.type === "delete-trigger" && <DeleteTrigger token={token} trigger={modal.trigger}
      templateCount={templates.filter((item) => item.trigger === modal.trigger.id).length}
      onClose={() => setModal(null)} onDeleted={(id) => { onTriggerDeleted(id); setNotice("Trigger deleted."); }} />}
    {modal?.type === "trigger" && <CreateTrigger token={token} onClose={() => setModal(null)} onSaved={onTriggerSaved} />}
  </>;
}

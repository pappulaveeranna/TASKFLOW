import { useEffect, useRef, useState } from "react";
import { Bell, Camera, Check, ChevronRight, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";
import { useToast } from "../context/ToastContext";
import { useAuth } from "../context/AuthContext";

const profileSectionIds = ["personal", "security", "notifications"];

export default function Profile() {
  const [activeSection, setActiveSection] = useState(() => {
    const section = window.location.hash.slice(1);
    return profileSectionIds.includes(section) ? section : "personal";
  });
  const [saved, setSaved] = useState(false);
  const [notifications, setNotifications] = useState(true);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [photoError, setPhotoError] = useState("");
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);
  const [passwords, setPasswords] = useState({ current: "", next: "", confirm: "" });
  const [passwordError, setPasswordError] = useState("");
  const [changingPassword, setChangingPassword] = useState(false);
  const fileInput = useRef(null);
  const notify = useToast();
  const { user, updateProfile, updateProfilePhoto, changePassword } = useAuth();

  useEffect(() => {
    setName(user?.name || "");
  }, [user?.name]);

  useEffect(() => {
    const syncActiveSection = () => {
      const section = window.location.hash.slice(1);
      if (!profileSectionIds.includes(section)) return;
      setActiveSection(section);
      document.getElementById(section)?.scrollIntoView?.({
        behavior: "smooth",
        block: "start",
      });
    };

    window.addEventListener("hashchange", syncActiveSection);
    window.addEventListener("popstate", syncActiveSection);
    if (window.location.hash) syncActiveSection();
    return () => {
      window.removeEventListener("hashchange", syncActiveSection);
      window.removeEventListener("popstate", syncActiveSection);
    };
  }, []);

  const selectSection = (section, event) => {
    event.preventDefault();
    if (window.location.hash !== `#${section}`) {
      window.location.hash = section;
    }
    setActiveSection(section);
    document.getElementById(section)?.scrollIntoView?.({
      behavior: "smooth",
      block: "start",
    });
  };

  const initials = user?.name
    ?.trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase() || "U";

  const saveProfile = async (event) => {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      await updateProfile(name);
      setSaved(true);
      notify("Profile changes saved.");
      window.setTimeout(() => setSaved(false), 1800);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSaving(false);
    }
  };

  const uploadPhoto = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setPhotoError("");
    if (!["image/jpeg", "image/png", "image/gif"].includes(file.type)) {
      setPhotoError("Choose a JPG, GIF, or PNG image.");
      return;
    }
    if (file.size > 1_048_576) {
      setPhotoError("Photo must be no larger than 1 MB.");
      return;
    }

    setUploadingPhoto(true);
    try {
      const photoData = await readFileAsDataUrl(file);
      await updateProfilePhoto(photoData);
      notify("Profile photo updated.");
    } catch (uploadError) {
      setPhotoError(uploadError.message);
    } finally {
      setUploadingPhoto(false);
    }
  };

  const savePassword = async (event) => {
    event.preventDefault();
    setPasswordError("");
    if (passwords.next !== passwords.confirm) {
      setPasswordError("New passwords do not match.");
      return;
    }

    setChangingPassword(true);
    try {
      await changePassword(passwords.current, passwords.next);
      setPasswords({ current: "", next: "", confirm: "" });
      setPasswordOpen(false);
      notify("Password changed successfully.");
    } catch (changeError) {
      setPasswordError(changeError.message);
    } finally {
      setChangingPassword(false);
    }
  };

  const updatePasswordField = (field) => (event) => {
    setPasswords((current) => ({ ...current, [field]: event.target.value }));
  };

  return (
    <>
      <div className="page-header"><div><div className="eyebrow-label">ACCOUNT SETTINGS</div><h1>My profile</h1><p>Manage your personal information and preferences.</p></div></div>
      <div className="profile-layout">
        <aside className="profile-nav panel">
          <span className="profile-nav-label">SETTINGS</span>
          <a className={`profile-nav-item ${activeSection === "personal" ? "profile-nav-active" : ""}`} href="#personal" aria-current={activeSection === "personal" ? "location" : undefined} onClick={(event) => selectSection("personal", event)}><UserRound size={17} />Personal information<ChevronRight size={15} /></a>
          <a className={`profile-nav-item ${activeSection === "security" ? "profile-nav-active" : ""}`} href="#security" aria-current={activeSection === "security" ? "location" : undefined} onClick={(event) => selectSection("security", event)}><LockKeyhole size={17} />Password & security<ChevronRight size={15} /></a>
          <a className={`profile-nav-item ${activeSection === "notifications" ? "profile-nav-active" : ""}`} href="#notifications" aria-current={activeSection === "notifications" ? "location" : undefined} onClick={(event) => selectSection("notifications", event)}><Bell size={17} />Notifications<ChevronRight size={15} /></a>
        </aside>
        <div className="profile-content">
          <form className="panel profile-form" id="personal" onSubmit={saveProfile}>
            <div className="profile-section-heading"><div><h2>Personal information</h2><p>Update your photo and personal details.</p></div></div>
            <div className="profile-avatar-row"><span className="profile-large-avatar">{user?.profile_photo ? <img src={user.profile_photo} alt="Profile" /> : initials}<span className="online-indicator" /></span><span className="profile-photo-meta"><strong>Profile photo</strong><small>JPG, GIF or PNG. 1MB max.</small></span><input ref={fileInput} className="visually-hidden" type="file" accept="image/jpeg,image/png,image/gif" aria-label="Choose profile photo" onChange={uploadPhoto} /><button className="button button-outline button-small" type="button" disabled={uploadingPhoto} onClick={() => fileInput.current?.click()}><Camera size={15} />{uploadingPhoto ? "Uploading..." : "Change photo"}</button></div>
            {photoError && <p className="form-error" role="alert">{photoError}</p>}
            <div className="profile-fields">
              <label className="profile-field-full">Full name<input value={name} onChange={(event) => setName(event.target.value)} required minLength={1} maxLength={100} /></label>
              <label className="profile-field-full">Email address<div className="input-with-icon"><Mail size={16} /><input type="email" value={user?.email || ""} readOnly /></div></label>
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <div className="profile-save-row"><span>{saved && <><Check size={15} />Changes saved</>}</span><button className="button button-primary" type="submit" disabled={saving}>{saving ? "Saving..." : "Save changes"}</button></div>
          </form>
          <section className="panel preference-panel" id="notifications">
            <div className="profile-section-heading"><div><h2>Notifications</h2><p>Choose how TaskFlow keeps you in the loop.</p></div></div>
            <div className="preference-row"><span className="preference-icon"><Bell size={18} /></span><span className="preference-copy"><strong>Product updates</strong><small>Get notified about your assigned tasks and project updates.</small></span><button role="switch" aria-checked={notifications} className={`toggle-switch ${notifications ? "toggle-on" : ""}`} onClick={() => setNotifications((value) => !value)}><i /></button></div>
          </section>
          <section className="panel security-panel" id="security">
            <div className="profile-section-heading"><span className="security-icon"><ShieldCheck size={19} /></span><div><h2>Account security</h2><p>Your password is protected by the TaskFlow backend.</p></div></div>
            <button className="security-action" type="button" aria-expanded={passwordOpen} onClick={() => { setPasswordOpen((open) => { if (open) setPasswords({ current: "", next: "", confirm: "" }); return !open; }); setPasswordError(""); }}>Change password <ChevronRight size={16} /></button>
            {passwordOpen && <form className="password-change-form profile-fields" onSubmit={savePassword}>
              <label className="profile-field-full">Current password<input type="password" autoComplete="current-password" value={passwords.current} onChange={updatePasswordField("current")} maxLength={128} required /></label>
              <label className="profile-field-full">New password<input type="password" autoComplete="new-password" value={passwords.next} onChange={updatePasswordField("next")} minLength={8} maxLength={128} required /></label>
              <label className="profile-field-full">Confirm new password<input type="password" autoComplete="new-password" value={passwords.confirm} onChange={updatePasswordField("confirm")} minLength={8} maxLength={128} required /></label>
              {passwordError && <p className="form-error profile-field-full" role="alert">{passwordError}</p>}
              <div className="profile-field-full"><button className="button button-primary" type="submit" disabled={changingPassword}>{changingPassword ? "Changing..." : "Update password"}</button></div>
            </form>}
          </section>
        </div>
      </div>
    </>
  );
}

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") resolve(reader.result);
      else reject(new Error("Could not read the selected photo."));
    };
    reader.onerror = () => reject(new Error("Could not read the selected photo."));
    reader.readAsDataURL(file);
  });
}

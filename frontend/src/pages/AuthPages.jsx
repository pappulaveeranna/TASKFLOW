import { useState } from "react";
import { ArrowRight, Check, Command, Eye, EyeOff, LockKeyhole, Mail, UserRound } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

function AuthShell({ children, mode }) {
  return (
    <main className="auth-page">
      <section className="auth-brand-panel">
        <Link to="/login" className="brand-lockup auth-brand"><span className="brand-mark"><Command size={19} strokeWidth={2.8} /></span><span>taskflow<span className="brand-period">.</span></span></Link>
        <div className="auth-promo">
          <span className="eyebrow-pill"><span /> YOUR TEAM, IN SYNC</span>
          <h1>Make work<br />flow <em>beautifully.</em></h1>
          <p>Bring your projects, people, and progress together in one clear place.</p>
          <div className="auth-promo-visual">
            <div className="promo-chart-top"><span>Weekly progress</span><span className="promo-chart-value">+24.8% <ArrowRight size={13} /></span></div>
            <div className="promo-bars">{[38, 53, 44, 67, 55, 80, 68, 94, 75, 100, 79, 91].map((height, index) => <i key={index} style={{ height: `${height}%`, opacity: .38 + index * .05 }} />)}</div>
            <div className="promo-chart-days"><span>MON</span><span>TUE</span><span>WED</span><span>THU</span><span>FRI</span><span>SAT</span><span>SUN</span></div>
            <div className="promo-floating-card"><span className="promo-check"><Check size={14} /></span><span><b>Project on track</b><small>Website redesign · just now</small></span></div>
          </div>
        </div>
        <div className="auth-brand-footer"><span>© 2025 TaskFlow</span><span>Made for teams that care.</span></div>
      </section>
      <section className="auth-form-panel">
        <div className="auth-mobile-brand"><Link to="/login" className="brand-lockup"><span className="brand-mark"><Command size={18} strokeWidth={2.8} /></span><span>taskflow<span className="brand-period">.</span></span></Link></div>
        <div className="auth-form-wrap">
          <div className="auth-form-heading"><span className="auth-step">{mode === "login" ? "WELCOME BACK" : "GET STARTED"}</span><h2>{mode === "login" ? "Sign in to TaskFlow" : "Create your account"}</h2><p>{mode === "login" ? "Your team's next great week starts here." : "Start making room for the work that matters."}</p></div>
          {children}
          <div className="auth-switch">{mode === "login" ? <>New to TaskFlow? <Link to="/register">Create an account</Link></> : <>Already have an account? <Link to="/login">Sign in</Link></>}</div>
          <p className="auth-terms">By continuing, you agree to our <a href="#terms">Terms of Service</a> and <a href="#privacy">Privacy Policy</a>.</p>
        </div>
      </section>
    </main>
  );
}

function AuthField({ label, type, placeholder, icon: Icon, value, onChange, autoComplete, required = true }) {
  const [visible, setVisible] = useState(false);
  const password = type === "password";
  return (
    <label className="auth-field"><span>{label}</span>
      <div className="auth-input-wrap"><Icon size={17} /><input type={password && visible ? "text" : type} value={value} onChange={onChange} placeholder={placeholder} autoComplete={autoComplete} required={required} minLength={password ? 8 : undefined} />
        {password && <button className="password-toggle" type="button" aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible((current) => !current)}>{visible ? <EyeOff size={16} /> : <Eye size={16} />}</button>}
      </div>
    </label>
  );
}

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const { authError, clearAuthError, signIn } = useAuth();
  const navigate = useNavigate();
  const submit = async (event) => {
    event.preventDefault();
    if (!email.trim() || !password) return setError("Enter your email and password to continue.");
    setError("");
    clearAuthError();
    setSubmitting(true);
    try {
      await signIn(email, password);
      navigate("/dashboard");
    } catch (loginError) {
      setError(loginError.message);
    } finally {
      setSubmitting(false);
    }
  };
  return (
    <AuthShell mode="login">
      <form className="auth-form" onSubmit={submit}>
        <AuthField label="Email address" type="email" placeholder="you@company.com" icon={Mail} value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
        <AuthField label="Password" type="password" placeholder="Enter your password" icon={LockKeyhole} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
        {(error || authError) && <p className="form-error" role="alert">{error || authError}</p>}
        <button className="button button-primary auth-submit" type="submit" disabled={submitting}>{submitting ? "Signing in..." : "Sign in"} <ArrowRight size={17} /></button>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const { authError, clearAuthError, register } = useAuth();
  const navigate = useNavigate();
  const change = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));
  const submit = async (event) => {
    event.preventDefault();
    if (form.password.length < 8) return setError("Use at least 8 characters for your password.");
    setError("");
    clearAuthError();
    setSubmitting(true);
    try {
      await register(form);
      navigate("/dashboard");
    } catch (registrationError) {
      setError(registrationError.message);
    } finally {
      setSubmitting(false);
    }
  };
  return (
    <AuthShell mode="register">
      <form className="auth-form" onSubmit={submit}>
        <AuthField label="Your name" type="text" placeholder="Alex Morgan" icon={UserRound} value={form.name} onChange={change("name")} autoComplete="name" />
        <AuthField label="Work email" type="email" placeholder="you@company.com" icon={Mail} value={form.email} onChange={change("email")} autoComplete="email" />
        <AuthField label="Password" type="password" placeholder="At least 8 characters" icon={LockKeyhole} value={form.password} onChange={change("password")} autoComplete="new-password" />
        {(error || authError) && <p className="form-error" role="alert">{error || authError}</p>}
        <label className="remember-check register-check"><input type="checkbox" required /> <span>I agree to the Terms of Service and Privacy Policy.</span></label>
        <button className="button button-primary auth-submit" type="submit" disabled={submitting}>{submitting ? "Creating account..." : "Create account"} <ArrowRight size={17} /></button>
      </form>
    </AuthShell>
  );
}

export default function AuthPages({ mode }) {
  return mode === "register" ? <RegisterPage /> : <LoginPage />;
}

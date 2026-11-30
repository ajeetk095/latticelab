import os, re, smtplib, urllib.parse
from email.message import EmailMessage
import streamlit as st
from utils import ui

ui.hero("✉️ Contact the Developer",
        "Send a message – delivered by e-mail if SMTP is configured, otherwise opens your mail app.")
D = ui.DEV

# ---------------------------------------------------------------------------
# FIX: form reset. Every widget key carries a generation number. After a
# successful send we bump the number and rerun -> the form is rebuilt with
# new (empty) widget keys. Validation errors do NOT bump it, so the user's
# input is never wiped by a failed attempt.
# ---------------------------------------------------------------------------
gen = st.session_state.get("contact_gen", 0)

# tidy up the keys belonging to the previous generation
if gen:
    for k in ("name", "email", "subject", "msg"):
        old = f"{k}_{gen - 1}"
        if old in st.session_state:
            del st.session_state[old]

# success message queued just before st.rerun(); shown after the reset
flash = st.session_state.get("contact_flash")
if flash:
    del st.session_state["contact_flash"]
    st.success(flash)

with st.form(f"contact_form_{gen}"):
    name    = st.text_input("Name *",    key=f"name_{gen}")
    email   = st.text_input("Email *",   key=f"email_{gen}")
    subject = st.text_input("Subject *", key=f"subject_{gen}")
    msg     = st.text_area("Message *", height=160, key=f"msg_{gen}")
    ok = st.form_submit_button("Send", type="primary")

if ok:
    errs = []
    if len(name.strip()) < 2:
        errs.append("Please enter your name.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        errs.append("Please enter a valid email address.")
    if len(subject.strip()) < 3:
        errs.append("Please enter a subject (at least 3 characters).")
    if len(msg.strip()) < 10:
        errs.append("Message must be at least 10 characters.")

    if errs:
        for e in errs:
            st.error(e)
    else:
        full_subject = f"[LatticeLab] {subject.strip()} – from {name.strip()}"
        smtp_ok = False
        try:
            try:
                s = dict(st.secrets["smtp"])          # preferred: [smtp] section
            except Exception:
                s = {}

            def pick(key, default=None):
                # 1) [smtp] section  2) flat SMTP_X  3) flat lowercase key  4) env var
                for src in (
                    s.get(key),
                    st.secrets.get(f"SMTP_{key.upper()}"),
                    st.secrets.get(key),
                    os.environ.get(f"SMTP_{key.upper()}"),
                ):
                    if src not in (None, ""):
                        return src
                return default

            host = str(pick("host", "smtp.gmail.com")).strip()
            port = int(pick("port", 465))
            user = pick("user")
            pwd  = pick("password")
            if not user or not pwd:
                raise KeyError("smtp user/password")
            user = str(user).strip()
            pwd  = str(pwd).replace(" ", "").strip()   # Gmail app passwords show with spaces

            m = EmailMessage()
            m["Subject"]  = full_subject
            m["From"]     = user
            m["To"]       = D["email"]
            m["Reply-To"] = email.strip()
            m.set_content(
                f"Name: {name.strip()}\nEmail: {email.strip()}\n"
                f"Subject: {subject.strip()}\n\n{msg.strip()}"
            )

            if port == 465:                            # implicit SSL
                with smtplib.SMTP_SSL(host, port, timeout=20) as srv:
                    srv.login(user, pwd)
                    srv.send_message(m)
            else:                                      # 587 -> STARTTLS
                with smtplib.SMTP(host, port, timeout=20) as srv:
                    srv.starttls()
                    srv.login(user, pwd)
                    srv.send_message(m)

            smtp_ok = True
        except KeyError:
            st.warning("SMTP user/password not found in the app secrets (see streamlit_config/secrets.toml.example).")
        except smtplib.SMTPAuthenticationError:
            st.warning("SMTP login failed. Use a Gmail App Password (not your normal password); 2-Step Verification must be on.")
        except Exception as e:
            st.warning(f"SMTP error: {type(e).__name__}: {e}")

        if smtp_ok:
            # ---- this is the bit that fixes it ----
            st.session_state["contact_flash"] = "Message sent – thank you!"
            st.session_state["contact_gen"]   = gen + 1   # new keys => empty form
            st.rerun()                                    # (<1.27: st.experimental_rerun())
        else:
            url = (
                f"mailto:{D['email']}?subject={urllib.parse.quote(full_subject)}"
                f"&body={urllib.parse.quote(msg + chr(10) + chr(10) + '— ' + name + ' (' + email + ')')}"
            )
            st.info("Direct sending didn't work, so use the button below to send from your mail app.")
            st.link_button("📨 Open in mail app", url)

st.markdown("#### Quick connect")
c = st.columns(3)
c[0].link_button("✉️ Email", f"mailto:{D['email']}", use_container_width=True)
c[1].link_button("💼 LinkedIn", D["linkedin"], use_container_width=True)
c[2].link_button("🐙 GitHub", D["github"], use_container_width=True)
ui.disclaimer()

import os, re, smtplib, urllib.parse
from email.message import EmailMessage
import streamlit as st
from utils import ui

ui.hero("✉️ Contact the Developer", "Send a message – delivered by e-mail if SMTP is configured, otherwise opens your mail app.")
D = ui.DEV

with st.form("contact"):
    name = st.text_input("Name *")
    email = st.text_input("Email *")
    subject = st.text_input("Subject *")
    msg = st.text_area("Message *", height=160)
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
                s = dict(st.secrets["smtp"])  # preferred: [smtp] section
            except Exception:
                s = {}

            def pick(key, default=None):
                # 1) [smtp] section  2) flat secret like SMTP_USER  3) flat lowercase key  4) environment variable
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
            pwd = pick("password")
            if not user or not pwd:
                raise KeyError("smtp user/password")
            user = str(user).strip()
            pwd = str(pwd).replace(" ", "").strip()  # Gmail app passwords are shown with spaces

            m = EmailMessage()
            m["Subject"] = full_subject
            m["From"] = user
            m["To"] = D["email"]
            m["Reply-To"] = email.strip()
            m.set_content(
                f"Name: {name.strip()}\nEmail: {email.strip()}\nSubject: {subject.strip()}\n\n{msg.strip()}"
            )

            if port == 465:  # implicit SSL
                with smtplib.SMTP_SSL(host, port, timeout=20) as srv:
                    srv.login(user, pwd)
                    srv.send_message(m)
            else:  # 587 -> STARTTLS
                with smtplib.SMTP(host, port, timeout=20) as srv:
                    srv.starttls()
                    srv.login(user, pwd)
                    srv.send_message(m)

            st.success("Message sent – thank you!")
            smtp_ok = True
        except KeyError:
            st.warning(f"SMTP user/password not found. Secret keys the app can see: {list(st.secrets.keys())}")
        except smtplib.SMTPAuthenticationError:
            st.warning("SMTP login failed. Use a Gmail App Password (not your normal password); 2-Step Verification must be on.")
        except Exception as e:
            st.warning(f"SMTP error: {type(e).__name__}: {e}")

        if not smtp_ok:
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

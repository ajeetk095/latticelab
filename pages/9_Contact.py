import re, smtplib, urllib.parse
from email.message import EmailMessage
import streamlit as st
from utils import ui

ui.hero("✉️ Contact the Developer", "Send a message – delivered by e-mail if SMTP is configured, otherwise opens your mail app.")
D = ui.DEV

with st.form("contact"):
    name = st.text_input("Name *")
    email = st.text_input("Email *")
    msg = st.text_area("Message *", height=160)
    ok = st.form_submit_button("Send", type="primary")

if ok:
    errs = []
    if len(name.strip()) < 2:
        errs.append("Please enter your name.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        errs.append("Please enter a valid email address.")
    if len(msg.strip()) < 10:
        errs.append("Message must be at least 10 characters.")

    if errs:
        for e in errs:
            st.error(e)
    else:
        smtp_ok = False
        try:
            s = st.secrets["smtp"]
            host = str(s.get("host", "smtp.gmail.com")).strip()
            port = int(s.get("port", 465))
            user = str(s["user"]).strip()
            pwd = str(s["password"]).replace(" ", "").strip()  # Gmail app passwords are shown with spaces

            m = EmailMessage()
            m["Subject"] = f"LatticeLab message from {name.strip()}"
            m["From"] = user
            m["To"] = D["email"]
            m["Reply-To"] = email.strip()
            m.set_content(f"From: {name.strip()} <{email.strip()}>\n\n{msg.strip()}")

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
        except KeyError as e:
            st.warning(f"Missing secret {e}. Secrets must be under an [smtp] section with host, port, user, password.")
        except smtplib.SMTPAuthenticationError:
            st.warning("SMTP login failed. Use a Gmail App Password (not your normal password); 2-Step Verification must be on.")
        except Exception as e:
            st.warning(f"SMTP error: {type(e).__name__}: {e}")

        if not smtp_ok:
            url = (
                f"mailto:{D['email']}?subject={urllib.parse.quote('LatticeLab message from ' + name)}"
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

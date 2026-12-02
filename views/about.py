"""About & Contact - developer profile and the contact form."""
import re
import smtplib
import time
import urllib.parse
from email.message import EmailMessage

import streamlit as st

from utils import config, ui

D = ui.DEV
ui.page_header("About & Contact", "Meet the developer, explore the project journey, or get in touch.")
view = ui.sections(["Developer profile", "Contact"], "ab_view")


def profile():
    ui.profile_photo(f"{D['name']}, LatticeLab developer")
    st.markdown(f"<div class='ll-page' style='text-align:center'><h1>{ui.esc(D['name'])}</h1>"
                "<p>AI · Machine Learning · Quantitative Finance</p></div>", unsafe_allow_html=True)
    links = [("Email", f"mailto:{D['email']}", ":material/mail:")]
    links += [(n, D[k], i) for n, k, i in (("LinkedIn", "linkedin", ":material/work:"), ("GitHub", "github", ":material/code:")) if ui.has_link(D[k])]
    for col, (label, url, icon) in zip(st.columns(len(links)), links):
        col.link_button(label, url, icon=icon, width="stretch")
    st.subheader("About me")
    st.markdown("""Hi, I'm Ajeet Kumar, a quantitative finance aspiring professional based in Bangalore, India. I hold a B.Tech in Information Technology from Dr. A.P.J. Abdul Kalam Technical University and an M.Tech in Computer Science and Engineering from Netaji Subhas University of Technology, New Delhi (CGPA: 7.92). I recently graduated from WorldQuant University with an M.Sc. in Financial Engineering, scoring 88%.

My work sits at the intersection of technology and finance. I'm skilled in Python, C++, and SQL, and I've spent the last few years applying quantitative methods — Markowitz MVO, Black-Litterman, Monte Carlo Simulation — alongside machine learning techniques like Random Forest and deep learning to real problems.

I've put this into practice through projects in portfolio optimization, Fama-French factor analysis, and covariance denoising, and through internships at Amul GCMMF and Algo8.ai, where I built AI-driven defect detection systems using computer vision. Along the way, I won 1st Place at the Algo8 ML Hackathon at IIT Kanpur and was felicitated by the President of India for academic excellence.

I'm now looking to bring this mix of finance and engineering skill to a full-time role in quantitative research or financial engineering — I'd love to hear from teams working on interesting problems in that space.""")
    a = st.columns(2)
    ui.card(a[0], "🎓 Education", "<b>M.Sc. Financial Engineering</b>, WorldQuant University (88%)<br>"
            "<b>M.Tech, Computer Science &amp; Engineering</b>, NSUT Delhi (CGPA 7.92)<br>"
            "<b>B.Tech, Information Technology</b>, Dr. A.P.J. Abdul Kalam Technical University")
    ui.card(a[1], "🛠️ Skills", " ".join(f'<span class="ll-pill">{s}</span>' for s in
            ["Artificial Intelligence", "Machine Learning", "Data Science", "Computer Vision", "Reinforcement Learning",
             "Portfolio Optimization", "Python", "C++", "SQL"]))
    with st.expander("Developer journey", expanded=False):
        for i, (t, d) in enumerate([("Idea", "Turn a coursework pricing project into a product-grade app."),
                                    ("Research", "Binomial/trinomial trees, parity, hedging, Asian options."),
                                    ("Data", "Parameter scenarios + free market data (Yahoo Finance)."),
                                    ("Model", "Vectorised pricers, exact Shapley explanations."),
                                    ("Testing", "Unit tests vs Black–Scholes and parity."),
                                    ("Deployment", "Streamlit Cloud, HF Spaces, Docker, Render, Railway."),
                                    ("Future vision", "Stochastic vol, exotics, calibrated live surfaces, GPU Monte Carlo.")], 1):
            st.markdown(f"**{i}. {t}** — {d}")


# ----------------------------------------------------------------------------- contact form
COOLDOWN_S = 30
CRLF = re.compile(r"[\r\n]+")


def _send(name: str, email: str, subject: str, msg: str) -> str | None:
    """Send via SMTP. Returns None on success, else a short user-safe reason (never raw exception text)."""
    user, pwd = config.get("smtp", "user"), config.get("smtp", "password")
    if not (user and pwd):
        return "not-configured"
    host = str(config.get("smtp", "host", "smtp.gmail.com")).strip()
    try:
        port = int(config.get("smtp", "port", 465))
    except (TypeError, ValueError):
        port = 465
    m = EmailMessage()
    m["Subject"] = CRLF.sub(" ", f"[LatticeLab] {subject} – from {name}")[:200]       # header-injection safe
    m["From"], m["To"], m["Reply-To"] = user, D["email"], email
    m.set_content(f"Name: {name}\nEmail: {email}\nSubject: {subject}\n\n{msg}")
    try:
        pwd = str(pwd).replace(" ", "")                                               # Gmail shows app passwords with spaces
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as srv:
                srv.login(str(user).strip(), pwd)
                srv.send_message(m)
        else:
            with smtplib.SMTP(host, port, timeout=20) as srv:
                srv.starttls()
                srv.login(str(user).strip(), pwd)
                srv.send_message(m)
        return None
    except smtplib.SMTPAuthenticationError:
        return "auth"
    except Exception:
        return "send"


def contact():
    st.caption("Delivered by e-mail when SMTP is configured; otherwise this opens your mail app.")
    gen = st.session_state.get("contact_gen", 0)           # bumping the generation rebuilds the form with empty widgets
    flash = st.session_state.pop("contact_flash", None)
    if flash:
        st.success(flash)
    with st.form(f"contact_form_{gen}"):
        name = st.text_input("Name *", key=f"name_{gen}", max_chars=80)
        email = st.text_input("Email *", key=f"email_{gen}", max_chars=120)
        subject = st.text_input("Subject *", key=f"subject_{gen}", max_chars=120)
        msg = st.text_area("Message *", height=150, key=f"msg_{gen}", max_chars=4000)
        ok = st.form_submit_button("Send", type="primary")
    if not ok:
        return
    name, email, subject, msg = (CRLF.sub(" ", name).strip(), CRLF.sub("", email).strip(), CRLF.sub(" ", subject).strip(), msg.strip())
    errs = []
    if len(name) < 2:
        errs.append("Please enter your name.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errs.append("Please enter a valid email address.")
    if len(subject) < 3:
        errs.append("Please enter a subject (at least 3 characters).")
    if len(msg) < 10:
        errs.append("Message must be at least 10 characters.")
    if errs:
        for e in errs:
            st.error(e)
        return
    wait = COOLDOWN_S - (time.time() - st.session_state.get("contact_last", 0))
    if wait > 0:
        st.warning(f"Please wait {int(wait) + 1} s before sending another message.")
        return
    reason = _send(name, email, subject, msg)
    if reason is None:
        st.session_state.update(contact_flash="Message sent – thank you!", contact_gen=gen + 1, contact_last=time.time())
        st.rerun()
    st.info({"not-configured": "Direct sending is not set up on this deployment, so use the button below to send from your mail app.",
             "auth": "The mail server rejected the login (use a Gmail App Password), so use the button below instead.",
             }.get(reason, "Direct sending didn't work, so use the button below to send from your mail app."))
    full_subject = f"[LatticeLab] {subject} – from {name}"
    body = f"{msg}\n\n— {name} ({email})"
    st.link_button("Open in mail app", f"mailto:{D['email']}?subject={urllib.parse.quote(full_subject)}&body={urllib.parse.quote(body)}",
                   icon=":material/mail:")


{"Developer profile": profile, "Contact": contact}[view]()

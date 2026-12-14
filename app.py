import re
import io
import difflib  # noqa: F401  (kept for easy extension)
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Web Access & URL Activity Checker", page_icon="🌐", layout="wide")

EXPECTED_FILENAME = r"^grade11_.+_web_access_url_activity\.txt$"

# ----------------------------------------------------------------------------
# QUESTION PROMPTS (used for the template and for the feedback screen)
# ----------------------------------------------------------------------------
QTEXT = {
    1: "What is a URL?",
    2: "What is DNS used for?",
    3: "Why does a browser need an IP address to contact a web server?",
    4: "What does the user do first when accessing a website?",
    5: "What happens after the browser finds the web server's IP address?",
    6: "Write the steps of accessing a web page in the correct order.",
    7: "Which software acted as the client?",
    8: "What information did you send in the URL parameters?",
    9: "What did the server return to your browser?",
    10: "What is an HTTP request?",
    11: "What is an HTTP response?",
    12: "Which website acted as the server in this test?",
    13: "Explain the request-response process in your own words.",
    14: "What does status code 200 mean?",
    15: "What does status code 404 mean?",
    16: "Which status code indicates a successful request?",
    17: "Why does a browser need a response status code?",
    18: "What did you observe when opening the two test addresses?",
    19: "What does HTTP stand for?",
    20: "What does HTTPS stand for?",
    21: "Give one major difference between HTTP and HTTPS.",
    22: "Why is HTTPS important when using websites?",
    23: "Which letters at the beginning of a URL indicate an HTTPS connection?",
    24: "What does URL stand for?",
    25: "What is the protocol in the sample URL?",
    26: "What is the subdomain?",
    27: "What is the domain name?",
    28: "What is the TLD?",
    29: "What is the subfolder or path?",
    30: "What is the slug or page name?",
    31: "What are the URL parameters?",
    32: "What is the fragment (#lesson) used for?",
    33: "Why is each part of a URL useful?",
    34: "Write the TLD for each of the four websites.",
    35: "What does .et represent?",
    36: "What is the difference between a gTLD and a ccTLD?",
    37: "Give two examples of generic TLDs and two of country-code TLDs.",
    38: "What is a URL parameter?",
    39: "Which symbol usually begins the query string?",
    40: "Which symbol separates one parameter from another?",
    41: "What does q commonly represent in a search URL?",
    42: "Give two other uses of URL parameters from your lesson notes.",
}

# ----------------------------------------------------------------------------
# MARKING SETUP
# Q[n] = (keywords, need, min_words, tip)
#   keywords  : regex alternatives; each distinct one found = one idea covered
#   need      : ideas needed for full credit
#   min_words : shorter answers lose half of that question's score
# Special questions (6, 37) are handled in code.
# ----------------------------------------------------------------------------
Q = {
    1: ([r"uniform resource locator", r"address", r"web", r"locat", r"website|page|resource"], 2, 3,
        "URL = Uniform Resource Locator, the address of a web page/resource"),
    2: ([r"domain", r"\bip\b", r"translat|convert|resolv|look\s?up|find|match|turn|map", r"name",
         r"address|phone ?book|directory"], 2, 5,
        "DNS translates a domain name into an IP address"),
    3: ([r"ip address|address", r"locat|find|reach|identif|connect|contact", r"server",
         r"computers?|machines?|numbers?|numeric", r"domain|name", r"cannot|can'?t|understand|communicat"], 2, 6,
        "Servers are located/identified by IP addresses, not names"),
    4: ([r"type|enter|typ|click|input|write", r"url|address|link|website|domain"], 2, 3,
        "The user types/enters the URL (or clicks a link)"),
    5: ([r"request", r"http", r"send|sent|sends|make|makes", r"server", r"browser", r"\bget\b"], 2, 5,
        "The browser sends an HTTP request to the web server"),
    7: ([r"browser|chrome|firefox|edge|safari|brave|opera"], 1, 1, "The web browser (e.g. Chrome) is the client"),
    8: ([r"student", r"grade\s?11|grade11", r"topic", r"web"], 3, 2,
        "student=grade11 and topic=web"),
    9: ([r"json", r"args|headers|url", r"data|information", r"request|details|response", r"origin|\bip\b"], 2, 4,
        "The server returned JSON describing your request (args, headers, url)"),
    10: ([r"ask|asks|sent|send|message", r"client|browser", r"server", r"resource|page|data|information|file",
          r"\bget\b|post", r"request"], 2, 6,
         "An HTTP request is a message from the client asking the server for a resource"),
    11: ([r"server", r"send|sent|reply|return|respond|answer", r"client|browser",
          r"content|page|data|status|html|file", r"message"], 2, 6,
         "An HTTP response is the server's reply (status + content) to the client"),
    12: ([r"httpbin"], 1, 1, "httpbin.org acted as the server"),
    13: ([r"request", r"server", r"response|reply|sent back|returns?", r"browser|client",
          r"display|show|json|page", r"url|address|parameter"], 3, 12,
         "Client sends request -> server processes it -> server sends response -> browser displays it"),
    14: ([r"success|successful|ok\b|worked|fine|correct|good"], 1, 2, "200 = OK / the request was successful"),
    15: ([r"not found|missing|does not exist|doesn'?t exist|cannot be found|can'?t be found|no page|error|"
          r"unavailable|not exist|client error"], 1, 2, "404 = Not Found (page/resource does not exist)"),
    16: ([r"200"], 1, 1, "200"),
    17: ([r"tell|inform|indicat|show|know|understand", r"success|fail|error|worked|problem|result|status",
          r"request", r"browser|client", r"handle|decide|action|display"], 2, 6,
         "It tells the browser whether the request succeeded or failed so it can react"),
    18: ([r"blank|empty|nothing", r"404|not found|error", r"200", r"page|status|result|display"], 2, 6,
         "200 looked blank/OK while 404 showed an error or not-found result"),
    19: ([r"hyper\s?text transfer protocol"], 1, 3, "HyperText Transfer Protocol"),
    20: ([r"hyper\s?text transfer protocol secure|http\s*secure|hypertext transfer protocol s"], 1, 3,
         "HyperText Transfer Protocol Secure"),
    21: ([r"encrypt", r"secure|safe|protect", r"not (?:secure|encrypted|safe)|insecure|unsecure|plain",
          r"ssl|tls|certificate", r"padlock|lock", r"data|information"], 2, 6,
         "HTTPS encrypts data; HTTP sends it unprotected"),
    22: ([r"encrypt|secure|safe|protect", r"privacy|private", r"hackers?|intercept|steal|eavesdrop|attackers?",
          r"password|data|information|payment", r"trust|identity|authentic", r"ssl|tls|certificate"], 2, 6,
         "HTTPS protects privacy/data from being stolen or intercepted"),
    23: ([r"https"], 1, 1, "HTTPS"),
    24: ([r"uniform resource locator"], 1, 3, "Uniform Resource Locator"),
    25: ([r"https"], 1, 1, "https"),
    26: ([r"www"], 1, 1, "www"),
    27: ([r"example"], 1, 1, "example"),
    28: ([r"com\b"], 1, 1, ".com"),
    29: ([r"courses|web-design"], 1, 1, "/courses (or /courses/web-design)"),
    30: ([r"web-design|web design"], 1, 1, "web-design"),
    31: ([r"grade", r"11", r"topic", r"urls"], 3, 3, "grade=11 and topic=urls"),
    32: ([r"section|part|specific|anchor|within|inside", r"jump|scroll|go to|navigat|move|direct|point",
          r"page|lesson|heading|element"], 2, 5,
         "The fragment points the browser to a specific section of the page"),
    33: ([r"protocol", r"domain|subdomain", r"path|folder", r"slug|page name", r"parameter|query",
          r"tld|top[- ]level", r"fragment", r"identif|locat|find|help|organi|direct|show|tell|specif"], 3, 12,
         "Explain what several parts do (protocol, domain, path, slug, parameters, TLD, fragment)"),
    34: ([r"et\b", r"org\b", r"uk\b"], 3, 3, ".et (or .gov.et), .org, .org, .uk (or .ac.uk)"),
    35: ([r"ethiopia"], 1, 1, ".et represents Ethiopia (a country-code TLD)"),
    36: ([r"generic", r"country", r"two letters?|two-letter|2 letters?", r"purpose|category|type|organi[sz]ation|any",
          r"specific|represent|nation"], 2, 8,
         "gTLD = generic/purpose (.com); ccTLD = a country (two letters, e.g. .et)"),
    38: ([r"key|value|pair", r"data|information|extra|additional", r"query|after|question mark|\?",
          r"url|link|address", r"pass|send|filter|search|change|customi[sz]e|tell"], 2, 6,
         "Extra key=value data added to a URL to pass information to the server"),
    39: ([r"\?", r"question mark"], 1, 1, "? (question mark)"),
    40: ([r"&", r"ampersand|and sign"], 1, 1, "& (ampersand)"),
    41: ([r"query|question|search|keyword"], 1, 1, "q = query (the search words)"),
    42: ([r"filter", r"listing", r"tracking|track|analytic|campaign|utm", r"pagination|page number|paging", r"sort"],
         2, 3, "Filtering, listings, tracking, pagination, sorting"),
}

GTLD = {"com", "org", "net", "edu", "gov", "info", "biz", "int", "mil"}
CCTLD = {"et", "uk", "ke", "de", "fr", "ng", "za", "jp", "cn", "au", "br", "ru", "eg", "sd", "tz", "ug", "ch", "nl"}

PARTS = {
    "1": ("Accessing a web page", list(range(1, 7)), 2.0),
    "2": ("Client-server request and response", list(range(7, 14)), 2.0),
    "3": ("HTTP status codes", list(range(14, 19)), 1.5),
    "4": ("HTTP vs HTTPS", list(range(19, 24)), 1.0),
    "5": ("Structure of a URL", list(range(24, 34)), 2.0),
    "6": ("Top-level domains", list(range(34, 38)), 0.5),
    "7": ("URL parameters in searching", list(range(38, 43)), 1.0),
}
PART8_TERMS = [("URL", r"\burl\b"), ("DNS", r"\bdns\b"), ("IP address", r"ip address"), ("browser", r"browser"),
               ("client", r"client"), ("HTTP request", r"http request"), ("web server", r"web\s?server"),
               ("HTTP response", r"http response"), ("status code", r"status code"), ("HTML", r"\bhtml\b"),
               ("HTTPS", r"https")]
ORDER_STAGES = [r"url|address|type|typ|enter", r"dns|ip address|look\s?up", r"request", r"server",
                r"response|sent back|reply|returns?", r"display|render|show|appear|load"]
LAST_Q = 42
AI_DEDUCTION = 2

# ----------------------------------------------------------------------------
# AI-USE DETECTION (heuristic)
# ----------------------------------------------------------------------------
AI_STRONG = [
    "as an ai", "language model", "chatgpt", "gpt-4", "gpt4", "openai", "copilot", "gemini", "claude",
    "bard", "i hope this helps", "i cannot", "i can't browse", "i don't have access", "i do not have access",
    "here is a", "here's a", "certainly!", "sure!", "great question", "as of my last", "knowledge cutoff",
    "generated by", "ai-generated",
]
AI_SOFT = [
    "delve", "tapestry", "furthermore", "moreover", "in conclusion", "it is important to note",
    "it's important to note", "plays a crucial role", "plays a pivotal role", "ever-evolving", "seamless",
    "robust", "leverage", "paramount", "multifaceted", "underscore", "in today's digital age",
    "digital landscape", "foster", "pivotal", "comprehensive overview", "in summary", "ensuring that",
    "crucial", "intricate", "testament", "navigate the", "realm of", "cornerstone", "bolster", "safeguard",
    "empower", "revolutioniz",
]


def detect_ai(text: str):
    low = text.lower()
    evidence = []
    strong = [p for p in AI_STRONG if p in low]
    soft = [p for p in AI_SOFT if p in low]
    md = len(re.findall(r"(?m)^\s*(?:#{1,6}\s|---+\s*$|\d+\.\s\*\*)", text)) + len(re.findall(r"\*\*[^*]+\*\*", text))
    dashes = text.count("—")
    emoji = len(re.findall(r"[✅❌🔒🌐🔥🚀💡📌]", text))
    if strong:
        evidence.append(f"Direct AI-related phrases found: {', '.join(strong)}")
    if len(soft) >= 4:
        evidence.append(f"Many AI-typical words/phrases ({len(soft)}): {', '.join(soft[:10])}")
    if md >= 4:
        evidence.append(f"Chatbot-style Markdown formatting (headings/bold) used {md} times")
    if dashes >= 4:
        evidence.append(f"Frequent em dashes ({dashes}) typical of AI text")
    if emoji >= 3:
        evidence.append("Chatbot-style emoji bullets/symbols")
    flagged = bool(strong) or len(evidence) >= 2 or len(soft) >= 6
    if flagged and not evidence:
        evidence.append(f"AI-typical vocabulary: {', '.join(soft[:10])}")
    return flagged, evidence


# ----------------------------------------------------------------------------
# PARSING + MARKING
# ----------------------------------------------------------------------------
NUM = re.compile(r"(?m)^[ \t]*(?:q(?:uestion)?\.?\s*)?(\d{1,2})\s*[\.\):\-]\s*")


def decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def clean(text: str) -> str:
    """Remove template comment lines (#...) and any retyped question prompts so they can't earn marks."""
    text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    for p in QTEXT.values():
        text = re.sub(re.escape(p), " ", text, flags=re.IGNORECASE)
    return text


def parse(text: str):
    part8, main = "", text
    h = re.search(r"(?im)^[ \t#*=\-]*part\s*8\b.*$", text)
    if h:
        main, part8 = text[: h.start()], text[h.end():]
    else:
        cur = 0
        for m in NUM.finditer(text):
            n = int(m.group(1))
            if n == 1 and cur >= 38:
                main, part8 = text[: m.start()], text[m.start():]
                break
            if cur < n <= LAST_Q and n - cur <= 3:
                cur = n
    marks, cur = [], 0
    for m in NUM.finditer(main):
        n = int(m.group(1))
        if cur < n <= LAST_Q and n - cur <= 3:
            marks.append((n, m.start(), m.end()))
            cur = n
    answers = {}
    header = main[: marks[0][1]] if marks else ""
    for i, (n, _, end) in enumerate(marks):
        stop = marks[i + 1][1] if i + 1 < len(marks) else len(main)
        answers[n] = answers.get(n, "") + main[end:stop]
    return header, answers, part8, bool(marks)


def find_hits(keys, low):
    return [k for k in keys if re.search(r"(?<![a-z0-9])(?:" + k + ")", low)]


def grade_question(n, ans):
    words = len(ans.split())
    if words == 0:
        return 0.0, [], "No answer found for this question."
    low = ans.lower()

    if n == 6:  # steps must appear in the correct order
        pos, seq, missing = 0, 0, []
        for st_re in ORDER_STAGES:
            m = re.search(st_re, low[pos:])
            if m:
                seq += 1
                pos += m.end()
            else:
                missing.append(st_re.split("|")[0])
        score = seq / len(ORDER_STAGES)
        if words < 15:
            score *= 0.5
        return round(score, 2), [], (f"{seq} of 6 stages found in the correct order "
                                     "(URL entered -> DNS/IP -> request -> server -> response -> page displayed)."
                                     + (" Short answer: score halved." if words < 15 else ""))
    if n == 37:
        toks = set(re.findall(r"[a-z]{2,4}", low))
        g, cc = toks & GTLD, toks & CCTLD
        score = 0.5 * min(len(g) / 2, 1) + 0.5 * min(len(cc) / 2, 1)
        return round(score, 2), sorted(g | cc), (f"{len(g)} of 2 generic TLDs and {len(cc)} of 2 country-code TLDs found. "
                                                 "Expected e.g. .com/.org and .et/.uk.")

    keys, need, min_words, tip = Q[n]
    hits = find_hits(keys, low)
    score = min(len(hits) / need, 1)
    note = ""
    if words < min_words:
        score *= 0.5
        note = f" The answer is too short ({words} words, at least {min_words} expected), so the score is halved."
    return round(score, 2), hits, f"{min(len(hits), need)} of {need} expected ideas found. Expected: {tip}.{note}"


def grade_part8(part8: str):
    if not part8.strip():
        return 0.0, "No Part 8 explanation found (use a 'PART 8' heading, or restart numbering at 1.)."
    low = part8.lower()
    steps = len(re.findall(r"(?m)^\s*\d+\s*[\.\):\-]\s*\S", part8))
    found = [t for t, p in PART8_TERMS if re.search(p, low)]
    missing = [t for t, p in PART8_TERMS if not re.search(p, low)]
    score = 0.5 * min(steps / 6, 1) + 0.5 * len(found) / len(PART8_TERMS)
    return round(score, 2), (f"{steps} numbered steps found (6 required). {len(found)} of 11 required terms used."
                             + (f" Missing: {', '.join(missing)}." if missing else ""))


def evaluate(raw_text):
    text = clean(raw_text)
    header, answers, part8, found = parse(text)
    whole = not found
    qres = {n: grade_question(n, text if whole else answers.get(n, "")) for n in range(1, LAST_Q + 1)}
    p8_score, p8_reason = grade_part8(part8)
    parts = []
    for key, (title, qs, max_m) in PARTS.items():
        avg = sum(qres[n][0] for n in qs) / len(qs)
        parts.append({"key": key, "title": title, "qs": qs, "max": max_m,
                      "mark": round(avg * max_m * 4) / 4, "avg": avg})
    names_ok = (len(header.split()) >= 5) if found else None
    return parts, qres, (p8_score, p8_reason), names_ok, whole


def shingles(text):
    w = re.findall(r"[a-z0-9']+", text.lower())
    return {" ".join(w[i:i + 5]) for i in range(max(len(w) - 4, 0))}


def template_text():
    out = ["Group name: ",
           "Class: ",
           "Members (full names): ",
           "",
           "# Type your answers after the number. Lines starting with # are ignored. Do not delete the numbers.",
           ""]
    for key, (title, qs, mx) in PARTS.items():
        out.append(f"PART {key} - {title.upper()}")
        for n in qs:
            out.append(f"# Q{n}. {QTEXT[n]}")
            out.append(f"{n}. ")
            out.append("")
    out += ["PART 8 - EXPLAIN THE WHOLE PROCESS (bonus practice)",
            "# Explain what happens after pressing Enter on https://www.example.com/courses/web-design?grade=11",
            "# Write at least 6 numbered steps using: URL, DNS, IP address, browser, client, HTTP request, web server,",
            "# HTTP response, status code, HTML, HTTPS.",
            "1. ", "2. ", "3. ", "4. ", "5. ", "6. "]
    return "\n".join(out)


# ----------------------------------------------------------------------------
# UI
# ----------------------------------------------------------------------------
st.title("🌐 Grade 11 Web Design & Development")
st.subheader("Practical Activity: Accessing the Web, HTTP/HTTPS and URL Structure")

tab_guide, tab_check = st.tabs(["📖 Student guide (read first)", "✅ Check my work"])

# ------------------------------- GUIDE TAB ----------------------------------
with tab_guide:
    st.header("1. How to submit")
    st.markdown(
        """
1. Open **Notepad** and type your **group name, class and the full names of all members** at the top.
2. Do the activity and type your answers in Notepad. **Number every answer** like this: `1.` `2.` `3.` ... `42.`
3. Put the final challenge under a heading **`PART 8`** and write at least **6 numbered steps** (`1.` to `6.`).
4. Save with **File > Save As**, choose **All Files**, and name the file exactly:
   `Grade11_GroupName_Web_Access_URL_Activity.txt`
5. Come to the **✅ Check my work** tab, upload your file and read your score and the reasons.
6. If you want to improve, edit the file in Notepad, save it and upload it again.
7. **Submit the .txt file to your teacher.** Your teacher will mark it with this same checker.
        """
    )
    st.download_button("⬇️ Download the answer template (.txt)", template_text(),
                       file_name="Grade11_GroupName_Web_Access_URL_Activity.txt", mime="text/plain")
    st.caption("The template already has the numbers 1-42 and Part 8. Rename it with your group name before submitting.")

    st.header("2. Rules")
    st.markdown(
        """
- Work in your group and let **every member participate**. Your teacher may ask any member to explain the work.
- **Answer in your own words.** Do not copy paragraphs from websites, lesson notes or other groups.
- **Do not use AI tools** (ChatGPT, Copilot, Gemini, etc.). If AI-related content is detected, **2 marks are deducted**.
- Do not create accounts, enter passwords, submit personal information or make payments.
- If a website does not load, write "Website did not load" and continue.
- Only submit **.txt** files. Word files, photos and ZIP files are not accepted.
- Do not copy another group's work. Very similar files are reported to the teacher.
        """
    )

    st.header("3. How you are evaluated")
    st.markdown(
        """
The checker reads the answer you typed after each number, then looks for the **key ideas** an answer should contain
(for example, for "What is DNS used for?" it looks for *translating a domain name into an IP address*).

- Each question gets a score from 0% to 100% depending on how many key ideas were found.
- Very short answers lose **half** of that question's score.
- Question 6 and Part 8 are also checked for **correct order** and **number of steps**.
- Question 37 needs **two generic TLDs and two country-code TLDs**.
- A part's mark is the average of its questions' scores, multiplied by the part's marks, rounded to the nearest 0.25.
- You will see **why** every score was given and **what was missing**.
        """
    )
    st.table(pd.DataFrame({
        "Part": ["1", "2", "3", "4", "5", "6", "7", "8"],
        "Topic": [PARTS[k][0] for k in PARTS] + ["Explain the whole process"],
        "Questions": ["1-6", "7-13", "14-18", "19-23", "24-33", "34-37", "38-42", "Steps 1-6"],
        "Marks": ["2", "2", "1.5", "1", "2", "0.5", "1", "Bonus practice (feedback only)"],
    }))
    st.info("Total = 10 marks. If AI-related content is detected, 2 marks are deducted (the final mark is never below 0).")
    st.warning("The checker only reads your typed text. It cannot see whether you really opened the websites, so your "
               "teacher may ask you to explain what you observed. Keyword checking can miss correct answers that use "
               "very different words, so the teacher has the final decision.")

# ------------------------------- CHECK TAB ----------------------------------
with tab_check:
    c_a, c_b = st.columns([1, 2])
    with c_a:
        group = st.text_input("Group name (optional)")
    with c_b:
        files = st.file_uploader("Upload your .txt file(s)", type=["txt"], accept_multiple_files=True)

    if not files:
        st.info("Upload your .txt file to see your score and the reasons. Read the Student guide tab first.")
    else:
        summary, store = [], {}
        prompt_sh = shingles(" ".join(QTEXT.values()))
        for f in files:
            text = decode(f.read())
            st.markdown("---")
            st.header(f"📄 {f.name}" + (f"  -  {group}" if group and len(files) == 1 else ""))

            if re.match(EXPECTED_FILENAME, f.name.strip().lower()):
                st.success("✅ File name follows the required format.")
            else:
                st.warning("⚠️ File name should be `Grade11_GroupName_Web_Access_URL_Activity.txt`.")

            if len(clean(text).split()) < 60:
                st.error("The file is almost empty. Please upload your full answers.")
                summary.append({"File": f.name, "Group": group, "Total before deduction /10": 0,
                                "AI flagged": "No", "AI deduction": 0, "Final /10": 0, "Note": "File too short"})
                continue

            parts, qres, (p8, p8_reason), names_ok, whole = evaluate(text)
            store[f.name] = shingles(clean(text)) - prompt_sh
            raw_total = sum(p["mark"] for p in parts)
            flagged, evidence = detect_ai(text)
            deduction = AI_DEDUCTION if flagged else 0
            final = max(0.0, raw_total - deduction)

            m1, m2, m3 = st.columns(3)
            m1.metric("Marks before deduction", f"{raw_total:.2f} / 10")
            m2.metric("AI deduction", f"-{deduction}")
            m3.metric("Final mark", f"{final:.2f} / 10")

            if flagged:
                st.error(f"⚠️ AI-related content detected: {AI_DEDUCTION} marks deducted.")
                for e in evidence:
                    st.write(f"- {e}")
                st.caption("This is a heuristic check, not proof. The teacher reviews it before confirming.")
            else:
                st.success("✅ No AI-related content detected, so no marks were deducted.")

            if whole:
                st.warning("No numbered answers (1., 2., 3. ...) were found, so the whole file was searched for every "
                           "question. Number your answers for an accurate mark.")
            if names_ok is False:
                st.warning("Group name, class and member names were not found at the top of the file.")

            st.subheader("Why you got this score")
            row = {"File": f.name, "Group": group}
            for p in parts:
                ratio = p["mark"] / p["max"]
                icon = "🟢" if ratio >= 0.85 else ("🟡" if p["mark"] > 0 else "🔴")
                with st.expander(f"{icon} Part {p['key']}: {p['title']}  -  {p['mark']:.2f} / {p['max']}", expanded=False):
                    for n in p["qs"]:
                        score, hits, reason = qres[n]
                        q_icon = "✅" if score >= 0.99 else ("🟡" if score > 0 else "❌")
                        st.markdown(f"{q_icon} **Q{n}. {QTEXT[n]}** - {score * 100:.0f}%")
                        st.caption(reason)
                    st.info(f"Reason: your questions in this part average {p['avg'] * 100:.0f}%, "
                            f"so the part mark is {p['mark']:.2f} out of {p['max']}.")
                row[f"Part {p['key']}"] = p["mark"]

            icon8 = "🟢" if p8 >= 0.85 else ("🟡" if p8 > 0 else "🔴")
            with st.expander(f"{icon8} Part 8: Explain the whole process (bonus practice, not added to the 10 marks)"):
                st.write(p8_reason)
                st.caption(f"Practice score: {p8 * 100:.0f}%. This part is feedback only.")
            row["Part 8 practice %"] = round(p8 * 100)

            row.update({"Total before deduction /10": raw_total, "AI flagged": "Yes" if flagged else "No",
                        "AI deduction": deduction, "Final /10": final, "AI evidence": " | ".join(evidence)})
            summary.append(row)

        # similarity between uploaded files
        names = list(store)
        sim = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b = store[names[i]], store[names[j]]
                if a and b:
                    jac = len(a & b) / len(a | b)
                    if jac >= 0.4:
                        sim.append((names[i], names[j], jac))
        if sim:
            st.markdown("---")
            st.error("🔎 Very similar work found between uploaded files (teacher to review):")
            for a, b, jac in sim:
                st.write(f"- **{a}** and **{b}**: {jac * 100:.0f}% of 5-word phrases are identical")

        if summary:
            st.markdown("---")
            st.header("📊 Summary")
            df = pd.DataFrame(summary)
            st.dataframe(df, use_container_width=True)
            buf = io.StringIO()
            df.to_csv(buf, index=False)
            st.download_button("⬇️ Download results (CSV)", buf.getvalue(),
                               file_name="evaluation_results.csv", mime="text/csv")
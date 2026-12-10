import os
import requests
import streamlit as st
from groq import Groq

LINKEDIN_POSTS_URL = "https://api.linkedin.com/rest/posts"
DEFAULT_LINKEDIN_VERSION = "202605"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


def get_secret(key: str, default: str = "") -> str:
    if key in st.secrets:
        return str(st.secrets[key])
    return os.environ.get(key, default)


def generate_linkedin_post(
    api_key: str,
    model: str,
    topic: str,
    details: str,
    audience: str,
    tone: str,
    include_hashtags: bool,
) -> str:
    client = Groq(api_key=api_key)

    system_prompt = (
        "You are an expert LinkedIn content writer. Write clear, high-value, "
        "detailed LinkedIn posts formatted for readability in the feed.\n"
        "Formatting rules:\n"
        "- Start with a strong hook on the first line.\n"
        "- Use short paragraphs (1-2 sentences) and clean line breaks.\n"
        "- Use concise bullet points with bold lead-ins when sharing frameworks, "
        "lessons, or steps.\n"
        "- Include full practical details based on the user's input rather than vague fluff.\n"
        "- End with a thoughtful question or call to action to spark discussion.\n"
        "- Do not wrap the output in markdown code blocks."
    )

    hashtag_rule = (
        "Add 3 to 5 relevant hashtags at the very end."
        if include_hashtags
        else "Do not include hashtags."
    )

    user_prompt = (
        f"Topic: {topic}\n"
        f"Target Audience: {audience}\n"
        f"Tone: {tone}\n"
        f"Key Details / Context to Include:\n{details or 'Provide thorough, practical industry insights.'}\n"
        f"{hashtag_rule}"
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        max_tokens=1200,
    )
    content = response.choices[0].message.content
    return (content or "").strip()


def publish_to_linkedin(
    access_token: str,
    author_urn: str,
    commentary: str,
    linkedin_version: str,
) -> tuple[bool, str]:
    headers = {
        "Authorization": f"Bearer {access_token.strip()}",
        "Linkedin-Version": linkedin_version.strip(),
        "X-Restli-Protocol-Version": "2.0.0",
        "Content-Type": "application/json",
    }

    payload = {
        "author": author_urn.strip(),
        "commentary": commentary,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }

    resp = requests.post(LINKEDIN_POSTS_URL, headers=headers, json=payload, timeout=30)
    if resp.status_code == 201:
        post_urn = resp.headers.get("x-restli-id", "Published")
        return True, f"Post published successfully! Post ID / URN: `{post_urn}`"

    return False, f"LinkedIn API error ({resp.status_code}): {resp.text}"


st.set_page_config(page_title="LinkedIn Post Agent", page_icon="💼", layout="wide")
st.title("LinkedIn Post Agent")
st.caption("Generate detailed LinkedIn posts with Groq and publish via LinkedIn REST API.")

with st.sidebar:
    st.header("Configuration")

    groq_api_key = st.text_input(
        "Groq API Key",
        value=get_secret("GROQ_API_KEY"),
        type="password",
        help="Get a key from console.groq.com",
    )
    groq_model = st.text_input(
        "Groq Model",
        value=get_secret("GROQ_MODEL", DEFAULT_GROQ_MODEL),
    )

    st.divider()
    st.subheader("LinkedIn Publishing")

    linkedin_token = st.text_input(
        "LinkedIn Access Token",
        value=get_secret("LINKEDIN_ACCESS_TOKEN"),
        type="password",
    )
    author_urn = st.text_input(
        "Author URN",
        value=get_secret("LINKEDIN_AUTHOR_URN"),
        placeholder="urn:li:person:YOUR_MEMBER_ID",
        help="Example: urn:li:person:abc123XYZ",
    )
    linkedin_version = st.text_input(
        "LinkedIn-Version (YYYYMM)",
        value=get_secret("LINKEDIN_VERSION", DEFAULT_LINKEDIN_VERSION),
        help="Monthly API version header, e.g. 202605",
    )

if "draft_post" not in st.session_state:
    st.session_state.draft_post = ""

col_left, col_right = st.columns([1, 1], gap="large")

with col_left:
    st.subheader("1. Topic & Details")
    topic = st.text_input(
        "Required Topic",
        placeholder="e.g., How to structure Python microservices for reliability",
    )
    details = st.text_area(
        "Full Details, Examples, or Takeaways",
        height=160,
        placeholder="Add specific metrics, lessons learned, steps, or points you want covered...",
    )
    audience = st.text_input(
        "Target Audience",
        value="Software engineers, founders, and tech leads",
    )
    tone = st.selectbox(
        "Tone",
        ["Practical & Insightful", "Educational & Structured", "Bold & Contrarian", "Story-Driven"],
    )
    include_hashtags = st.checkbox("Include hashtags at the end", value=True)

    if st.button("Generate LinkedIn Post", type="primary", use_container_width=True):
        if not groq_api_key.strip():
            st.error("Please enter your Groq API key in the sidebar.")
        elif not topic.strip():
            st.error("Please enter a topic.")
        else:
            with st.spinner("Drafting your post with Groq..."):
                try:
                    st.session_state.draft_post = generate_linkedin_post(
                        api_key=groq_api_key.strip(),
                        model=groq_model.strip() or DEFAULT_GROQ_MODEL,
                        topic=topic.strip(),
                        details=details.strip(),
                        audience=audience.strip(),
                        tone=tone,
                        include_hashtags=include_hashtags,
                    )
                except Exception as exc:
                    st.error(f"Error generating post: {exc}")

with col_right:
    st.subheader("2. Review & Publish")
    edited_post = st.text_area(
        "LinkedIn Post Draft (editable before posting)",
        value=st.session_state.draft_post,
        height=320,
    )
    st.session_state.draft_post = edited_post
    st.caption(f"Character count: {len(edited_post)} / 3,000 recommended max")

    confirm_publish = st.checkbox("I confirm I want to publish this post to LinkedIn now.")

    if st.button("Publish to LinkedIn", use_container_width=True):
        if not edited_post.strip():
            st.error("Generate or write a post before publishing.")
        elif not linkedin_token.strip() or not author_urn.strip():
            st.error("Please provide both a LinkedIn Access Token and Author URN.")
        elif not confirm_publish:
            st.warning("Check the confirmation box first to publish.")
        else:
            with st.spinner("Publishing to LinkedIn..."):
                ok, message = publish_to_linkedin(
                    access_token=linkedin_token,
                    author_urn=author_urn,
                    commentary=edited_post,
                    linkedin_version=linkedin_version,
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)

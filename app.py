
import streamlit as st
import sqlite3
import hashlib
import secrets
import asyncio
from pathlib import Path
from datetime import date, datetime

from agent.travel_graph import create_graph

# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="WanderAI | Smart Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "users.db"

# =====================================================
# DATABASE SETUP
# =====================================================

def create_database():

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            salt TEXT NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS travel_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            destination TEXT NOT NULL,
            starting_city TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            budget REAL NOT NULL,
            travel_plan TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def hash_password(password, salt):

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        100000
    ).hex()


def register_user(username, password):

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:

        cursor.execute(
            "INSERT INTO users VALUES (?, ?, ?)",
            (username, salt, password_hash)
        )

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


def verify_user(username, password):

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        "SELECT salt, password_hash FROM users WHERE username = ?",
        (username,)
    )

    user = cursor.fetchone()
    conn.close()

    if user:

        salt, saved_hash = user
        entered_hash = hash_password(password, salt)

        return secrets.compare_digest(saved_hash, entered_hash)

    return False


def save_travel_plan(username, destination, starting_city,
                     start_date, end_date, budget, travel_plan):

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO travel_history
        (username, destination, starting_city, start_date,
         end_date, budget, travel_plan, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        username,
        destination,
        starting_city,
        str(start_date),
        str(end_date),
        budget,
        travel_plan,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()


def get_travel_history(username):

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT destination, starting_city, start_date,
               end_date, budget, travel_plan, created_at
        FROM travel_history
        WHERE username = ?
        ORDER BY id DESC
    """, (username,))

    records = cursor.fetchall()
    conn.close()

    return records


create_database()

# =====================================================
# SESSION STATE
# =====================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "travel_plan" not in st.session_state:
    st.session_state.travel_plan = None

# =====================================================
# CUSTOM CSS
# =====================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background: linear-gradient(135deg, #f4f8fb, #eef4f1);
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}

.hero {
    background: linear-gradient(120deg, #123c38, #24796b);
    padding: 38px;
    border-radius: 22px;
    color: white;
    margin-bottom: 28px;
}

.hero h1 {
    color: white;
    font-size: 36px;
    font-weight: 800;
}

.hero p {
    color: #e1f4ee;
    font-size: 16px;
}

.section-card {
    background: white;
    padding: 25px;
    border-radius: 18px;
    border: 1px solid #e4ece9;
    margin-bottom: 20px;
}

.stButton > button {
    background: #176b5b;
    color: white;
    border: none;
    border-radius: 10px;
    min-height: 44px;
    font-weight: 700;
}

.stButton > button:hover {
    background: #104e43;
    color: white;
}

[data-testid="stSidebar"] {
    background: #eaf2ef;
}

h1, h2, h3 {
    color: #183d35;
}

</style>
""", unsafe_allow_html=True)

# =====================================================
# LOGIN AND REGISTRATION PAGE
# =====================================================

def login_page():

    st.markdown("""
    <div class="hero">
        <h1>✈️ Welcome to WanderAI</h1>
        <p>Your intelligent travel companion. Discover destinations,
        plan your journey and explore the world.</p>
    </div>
    """, unsafe_allow_html=True)

    left, center, right = st.columns([1, 1.3, 1])

    with center:

        st.subheader("Welcome Back 👋")

        st.write("Login to access your travel planner.")

        tab1, tab2 = st.tabs(["Login", "Create Account"])

        with tab1:

            username = st.text_input(
                "Username",
                key="login_username"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password"
            )

            if st.button("Login", use_container_width=True):

                if verify_user(username.strip(), password):

                    st.session_state.logged_in = True
                    st.session_state.username = username.strip()
                    st.session_state.travel_plan = None

                    st.rerun()

                else:
                    st.error("Invalid username or password.")

        with tab2:

            new_username = st.text_input(
                "Choose Username",
                key="register_username"
            )

            new_password = st.text_input(
                "Create Password",
                type="password",
                key="register_password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
                key="confirm_password"
            )

            if st.button("Create Account", use_container_width=True):

                if not new_username.strip() or not new_password:
                    st.warning("Please fill in all fields.")

                elif len(new_password) < 8:
                    st.warning("Password must contain at least 8 characters.")

                elif new_password != confirm_password:
                    st.error("Passwords do not match.")

                elif register_user(new_username.strip(), new_password):
                    st.success("Account created successfully! Please login.")

                else:
                    st.error("Username already exists.")

# =====================================================
# TRAVEL PLANNER PAGE
# =====================================================

def planner_page():

    st.markdown(f"""
    <div class="hero">
        <h1>Explore the World 🌍</h1>
        <p>Hello, {st.session_state.username}!</p>
        <p>Where would you like to travel next?
        Let AI create your personalized journey.</p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("Plan Your Next Adventure")

    st.markdown('<div class="section-card">', unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        destination = st.text_input(
            "📍 Destination",
            placeholder="Example: Ooty"
        )

    with col2:
        starting_city = st.text_input(
            "🚩 Starting City",
            placeholder="Example: Coimbatore"
        )

    st.markdown("### 📅 Travel Dates")

    date_col1, date_col2 = st.columns(2)

    with date_col1:
        start_date = st.date_input(
            "Travel Start Date",
            value=date.today(),
            min_value=date.today()
        )

    with date_col2:
        end_date = st.date_input(
            "Travel End Date",
            value=date.today(),
            min_value=start_date
        )

    days = (end_date - start_date).days + 1

    if end_date < start_date:
        st.warning("End date cannot be before the start date.")

    else:
        st.info(f"🗓️ Your trip duration: **{days} days**")

    col3, col4 = st.columns(2)

    with col3:
        people = st.number_input(
            "👥 Number of Travellers",
            min_value=1,
            max_value=20,
            value=2
        )

    with col4:
        budget = st.number_input(
            "💰 Total Budget (₹)",
            min_value=1000,
            value=15000,
            step=1000
        )

    interests = st.multiselect(
        "❤️ What do you enjoy?",
        [
            "Nature",
            "Sightseeing",
            "Waterfalls",
            "Adventure",
            "Shopping",
            "Food",
            "Historical Places",
            "Beaches",
            "Wildlife"
        ],
        default=["Nature", "Sightseeing", "Waterfalls"]
    )

    st.markdown('</div>', unsafe_allow_html=True)

    if st.button("✨ Generate My Travel Plan", use_container_width=True):

        if not destination.strip() or not starting_city.strip():
            st.warning("Please enter destination and starting city.")

        elif end_date <= start_date:
            st.warning("End date must be after start date.")

        elif not interests:
            st.warning("Please select at least one interest.")

        else:

            request = (
                f"Plan a trip to {destination} for {people} people. "
                f"Travel start date: {start_date}. "
                f"Travel end date: {end_date}. "
                f"Duration: {days} days. "
                f"My budget is {budget} rupees. "
                f"My interests are {', '.join(interests)}. "
                f"My starting city is {starting_city}."
            )

            with st.spinner("🤖 WanderAI is preparing your travel plan..."):

                try:

                    async def generate_plan():

                        graph = await create_graph()

                        return await graph.ainvoke(
                            {"request": request},
                            config={"recursion_limit": 20}
                        )

                    result = asyncio.run(generate_plan())

                    travel_plan = result["final_plan"]

                    st.session_state.travel_plan = travel_plan

                    save_travel_plan(
                        st.session_state.username,
                        destination,
                        starting_city,
                        start_date,
                        end_date,
                        budget,
                        travel_plan
                    )

                    st.success("Your travel plan has been generated and saved!")

                except Exception as e:
                    st.error(f"Unable to generate travel plan: {e}")

    if st.session_state.travel_plan:

        st.divider()

        st.markdown("""
        <div class="hero">
            <h1>🧳 Your Travel Plan is Ready!</h1>
            <p>Your personalized journey, powered by AI.</p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown(st.session_state.travel_plan)

        st.download_button(
            "📥 Download Travel Plan",
            data=st.session_state.travel_plan,
            file_name="my_travel_plan.md",
            mime="text/markdown",
            use_container_width=True
        )

# =====================================================
# MY ACCOUNT PAGE
# =====================================================

def account_page():

    st.title("👤 My Account")

    st.markdown(f"""
    <div class="section-card">
        <h3>Welcome, {st.session_state.username}!</h3>
        <p>Your account is active.</p>
        <p>Explore your travel plans using WanderAI.</p>
    </div>
    """, unsafe_allow_html=True)

# =====================================================
# TRAVEL HISTORY PAGE
# =====================================================

def history_page():

    st.title("🧳 My Travel History")

    records = get_travel_history(st.session_state.username)

    if not records:
        st.info("You haven't generated any travel plans yet.")

    else:

        for record in records:

            destination, starting_city, start_date, end_date, budget, plan, created_at = record

            with st.expander(f"🌍 {destination} | {start_date} to {end_date}"):

                st.write("**Starting City:**", starting_city)
                st.write("**Budget:** ₹", budget)
                st.write("**Created At:**", created_at)

                st.markdown(plan)

                st.download_button(
                    "Download This Plan",
                    data=plan,
                    file_name=f"{destination}_travel_plan.md",
                    mime="text/markdown",
                    key=f"download_{created_at}_{destination}"
                )

# =====================================================
# MAIN APPLICATION
# =====================================================

if not st.session_state.logged_in:

    login_page()

else:

    with st.sidebar:

        st.markdown("## ✈️ WanderAI")

        st.caption("AI-Powered Travel Assistant")

        st.divider()

        st.write(f"Welcome, **{st.session_state.username}**!")

        page = st.radio(
            "Navigation",
            [
                "🏠 Plan Your Trip",
                "🧳 My Travel History",
                "👤 My Account",
                "🚪 Logout"
            ]
        )

        st.divider()

        st.caption("Powered by Generative AI")
        st.caption("Python | LangGraph | MCP | Groq")

    if page == "🏠 Plan Your Trip":

        planner_page()

    elif page == "🧳 My Travel History":

        history_page()

    elif page == "👤 My Account":

        account_page()

    elif page == "🚪 Logout":

        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.travel_plan = None

        st.rerun()

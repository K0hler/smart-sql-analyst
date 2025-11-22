import streamlit as st
import pandas as pd
from agent import SQLAgent
from database import test_connection
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up the Streamlit app
st.set_page_config(page_title="Smart SQL Analyst", page_icon="📊", layout="wide")
st.title("Smart SQL Analyst 📊")
st.caption("Ask questions about your data in natural language")

# Sidebar for API configuration
with st.sidebar:
    st.header("Configuration")

    # Load defaults from .env file
    default_api_key = os.getenv("OPENAI_API_KEY", "")
    default_api_base = os.getenv("LOCAL_LLM_API_BASE", "")
    default_model_name = os.getenv("LLM_MODEL_NAME", "gpt-4o")
    default_db_path = os.getenv("DB_PATH", "data/sales.db")

    # Option to use local LLM or OpenAI
    llm_type = st.radio("Select LLM type:", ["OpenAI", "Local LLM"],
                        index=0 if default_api_base == "" else 1)

    if llm_type == "OpenAI":
        openai_api_key = st.text_input("OpenAI API Key", type="password",
                                       value=default_api_key,
                                       placeholder="Enter your OpenAI API key here...")
        api_base = None
        model_name = st.selectbox("Model", ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"],
                                  index=["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"].index(default_model_name)
                                  if default_model_name in ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"] else 0)
    else:  # Local LLM
        openai_api_key = st.text_input("API Key", type="password",
                                       value=os.getenv("LOCAL_LLM_API_KEY", "sk-xxx"),
                                       placeholder="Enter API key if required by your local server...")
        api_base = st.text_input("API Base URL",
                                 value=default_api_base,
                                 placeholder="e.g., http://localhost:1234/v1",
                                 help="URL to your local LLM API endpoint")
        model_name = st.text_input("Model Name",
                                   value=default_model_name,
                                   placeholder="e.g., llama-2, mistral, etc.")

    st.info("ℹ️ Your API key is stored only in memory during this session.")

# Validate inputs
if llm_type == "OpenAI" and not openai_api_key:
    st.warning("⚠️ Please enter your OpenAI API key to continue.")
    st.stop()

if llm_type == "Local LLM" and not api_base:
    st.warning("⚠️ Please enter the API Base URL for your local LLM.")
    st.stop()

# Database configuration in sidebar
with st.sidebar:
    st.subheader("База данных")
    # Load default from .env file
    default_db_path = os.getenv("DB_PATH", "data/sales.db")
    db_path = st.text_input("Путь к базе данных", value=default_db_path,
                           help="Путь к SQLite файлу или строка подключения")

    # Button to test database connection
    if st.button("Тест подключения"):
        try:
            if test_connection(db_path):
                st.success(f"Подключение к {db_path} успешно!")

                # Initialize agent with new database if not already done
                api_config = (llm_type, openai_api_key, api_base, model_name)
                if "agent" not in st.session_state or st.session_state.get("api_config") != api_config:
                    os.environ["OPENAI_API_KEY"] = openai_api_key
                    st.session_state.agent = SQLAgent(
                        db_path=db_path,
                        model_name=model_name,
                        api_base=api_base,
                        api_key=openai_api_key
                    )
                    st.session_state.api_config = api_config
                    st.session_state.db_path = db_path
                else:
                    # Update database connection if path changed
                    if st.session_state.get("db_path") != db_path:
                        st.session_state.agent.update_db_connection(db_path)
                        st.session_state.db_path = db_path
            else:
                st.error(f"Не удалось подключиться к {db_path}")
        except Exception as e:
            st.error(f"Ошибка подключения: {str(e)}")

# Initialize the SQL Agent using session state to persist across reruns
api_config = (llm_type, openai_api_key, api_base, model_name)
if "agent" not in st.session_state or st.session_state.get("api_config") != api_config:
    # Set the API key in environment for Langchain
    os.environ["OPENAI_API_KEY"] = openai_api_key
    st.session_state.agent = SQLAgent(
        db_path=db_path,
        model_name=model_name,
        api_base=api_base,
        api_key=openai_api_key
    )
    st.session_state.api_config = api_config
    st.session_state.db_path = db_path

agent = st.session_state.agent

# Initialize session state for chat messages
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask a question about your data..."):
    # Add user message to session state
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("Анализирую базу данных..."):
            try:
                # Get response from the SQL agent
                response = agent.ask(prompt)
                
                # Display the natural language answer
                st.markdown(response["answer"])
                
                # Show SQL query, data and visualization in an expander
                with st.expander("Показать SQL, Данные и Визуализацию"):
                    st.code(response["query"], language="sql")

                    if not response["data"].empty:
                        st.dataframe(response["data"])

                        # Show visualization if suggested
                        viz_info = response["visualization"]
                        if viz_info["type"] and viz_info["type"] != "table":
                            st.write(f"**Визуализация:** {viz_info['info']}")

                            # Create appropriate visualization based on suggestion
                            df = response["data"]
                            viz_type = viz_info["type"]

                            if viz_type == "line" and "x" in viz_info and "y" in viz_info:
                                try:
                                    import plotly.express as px
                                    fig = px.line(df, x=viz_info["x"], y=viz_info["y"],
                                                 title=f"Line chart: {viz_info['x']} vs {viz_info['y']}")
                                    st.plotly_chart(fig, use_container_width=True)
                                except:
                                    # Fallback to Streamlit's built-in chart if plotly fails
                                    st.line_chart(df.set_index(viz_info["x"])[viz_info["y"]])

                            elif viz_type == "bar" and "x" in viz_info and "y" in viz_info:
                                try:
                                    import plotly.express as px
                                    fig = px.bar(df, x=viz_info["x"], y=viz_info["y"],
                                                title=f"Bar chart: {viz_info['x']} vs {viz_info['y']}")
                                    st.plotly_chart(fig, use_container_width=True)
                                except:
                                    # Fallback to Streamlit's built-in chart
                                    st.bar_chart(df.set_index(viz_info["x"])[viz_info["y"]])

                            elif viz_type == "scatter" and "x" in viz_info and "y" in viz_info:
                                try:
                                    import plotly.express as px
                                    fig = px.scatter(df, x=viz_info["x"], y=viz_info["y"],
                                                    title=f"Scatter plot: {viz_info['x']} vs {viz_info['y']}")
                                    st.plotly_chart(fig, use_container_width=True)
                                except:
                                    # Streamlit doesn't have a direct scatter chart, so use alternative
                                    st.write("Scatter plot visualization")
                                    st.dataframe(df)
                    else:
                        st.info("Запрос не вернул данных.")

                # Add assistant response to session state
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"{response['answer']}\n\n<details><summary>SQL Query and Data</summary>\n\n```sql\n{response['query']}\n```\n\nData:\n\n{response['data'].to_string() if not response['data'].empty else 'No data returned'}\n\nVisualization: {response['visualization']}\n\n</details>"
                })
                
            except Exception as e:
                error_msg = f"An error occurred: {str(e)}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
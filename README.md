# llm-chat-client-tkinter
An LLM-based chatbot application I built in Python. I was inspired by Andrew NG's courses on DeepMind.AI but decided to iterate further and integrate a working GUI into this project. 
System parameters and APIs are interchangeable. I have succesffuly integrated different large language model APIs. Tested with OpenAI, Meta and Anthropic.
Claude so far has been the most sophisticated and articulate LLM to use as a basis for this Chatbot.

## Features

- **Streaming Chat Interface**: Clean, responsive chat window with user and assistant message bubbles
- **Conversation Persistence**: Automatically saves and loads chat sessions with conversation history sidebar
- **Customizable Parameters**: Adjust temperature and top-p sampling controls to fine-tune model behavior through a settings dialog
- **Multi-line Input**: Text area for composing longer messages with proper formatting
- **Settings Persistence**: Model parameters are saved across sessions
- **API Key Management**: Secure API key storage with automatic prompting if not found
- **Custom Styling**: Modern dark theme with customizable color scheme
- **Conversation Management**: Create new chats, switch between saved conversations, and delete old sessions
- **Error Handling**: Automatic fallback to alternative models if primary model fails

## Technologies Used

- **Python 3.x**
- **Tkinter**: GUI framework for the interface
- **Anthropic API**: Claude integration for LLM responses
- **python-dotenv**: Secure API key management
- **Pillow (PIL)**: Optional logo/image support
- **JSON**: Conversation data persistence

## What I Learned

Building this project taught me practical skills in API integration, asynchronous programming with threading, state management, and creating user-friendly desktop applications. I gained hands-on experience comparing different LLM providers and understanding how parameters affect model behavior.


## Installation

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Add your API key to `.env` file: `ANTHROPIC_API_KEY=your_key_here`
4. Run: `python llm_chat_client_tkinter.py` (or whatever your main file is called)

## Future Improvements

- Migration to PyQt6 for enhanced UI (see llm-chat-client-pyqt6 repo)
- Additional model providers
- Voice input/output capabilities



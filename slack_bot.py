import os
import threading
from slack_sdk import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.response import SocketModeResponse
from slack_sdk.socket_mode.request import SocketModeRequest
from config import Config
import database
import llm_engine

# Global variables for Slack Clients
slack_web_client = None
slack_socket_client = None

if Config.is_slack_configured():
    try:
        slack_web_client = WebClient(token=Config.SLACK_BOT_TOKEN)
        slack_socket_client = SocketModeClient(
            app_token=Config.SLACK_APP_TOKEN,
            web_client=slack_web_client
        )
        print("Slack client successfully initialized.")
    except Exception as e:
        print(f"Error initializing Slack clients: {e}")
else:
    print("Warning: Slack Bot Token or App Token is missing in .env. Running in Mock/Simulator Mode.")

# --- Slack Bot Alerts (Incoming Messages to Channel) ---

def notify_new_candidate(candidate_id: int, evaluation: dict):
    """
    Sends a beautiful Block Kit interactive card to the Slack Channel
    """
    # Check if channel configured
    channel = Config.SLACK_CHANNEL_ID or "#candidates"
    
    # Construct Block Kit Payload
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🚀 New CV Screened - RMS Outbox System"
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Name:* {evaluation['name']}"},
                {"type": "mrkdwn", "text": f"*Fit Score:* `{evaluation['fit_score']}%`"}
            ]
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*AI Summary:*\n{evaluation['raw_summary']}"
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Matched Skills:*\n{', '.join(evaluation['matched_skills']) if evaluation['matched_skills'] else 'None'}"},
                {"type": "mrkdwn", "text": f"*Missing Skills:*\n{', '.join(evaluation['missing_skills']) if evaluation['missing_skills'] else 'None'}"}
            ]
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "✅ Shortlist"},
                    "style": "primary",
                    "value": f"shortlist_{candidate_id}",
                    "action_id": "btn_shortlist"
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "❌ Disqualify"},
                    "style": "danger",
                    "value": f"disqualify_{candidate_id}",
                    "action_id": "btn_disqualify"
                }
            ]
        }
    ]

    print(f"[Slack Notification Send] Pushing alert card to channel {channel} for candidate {evaluation['name']}")
    
    if slack_web_client:
        try:
            slack_web_client.chat_postMessage(
                channel=channel,
                text=f"New Candidate CV: {evaluation['name']}",
                blocks=blocks
            )
        except Exception as e:
            print(f"Error posting block kit message to Slack: {e}")
    else:
        # Mock mode log
        print(f"--- MOCK SLACK NOTIFICATION CARD SENT TO {channel} ---")
        import pprint
        pprint.pprint(blocks)

# --- Slack Socket Mode Events Processor ---

def handle_socket_event(client: SocketModeClient, req: SocketModeRequest):
    """
    Listener for Socket Mode events (direct messages, button clicks)
    """
    try:
        # 1. Handle Slash Command / Direct Message Text parsing
        if req.type == "events_api":
            event = req.payload["event"]
            
            # Filter out bot self-messages to avoid loops
            if event.get("bot_id"):
                client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
                return
                
            event_type = event.get("type")
            
            if event_type == "message" and "text" in event:
                text = event["text"]
                user = event["user"]
                channel = event["channel"]
                
                print(f"[Slack bot DM received] from User: {user}. Content: '{text}'")
                
                # Check if text contains feedback details
                # Format expected: "Feedback for Name: comments..."
                if "feedback" in text.lower():
                    # Process feedback asynchronously so we release the WebSocket block instantly
                    threading.Thread(target=process_slack_feedback, args=(text, user, channel)).start()
                    
                    # Respond to Slack acknowledging receipt
                    slack_web_client.chat_postMessage(
                        channel=channel,
                        text="⏳ Analyzing your feedback message using the AI Service parser..."
                    )
                else:
                    slack_web_client.chat_postMessage(
                        channel=channel,
                        text="🤖 Hello! I am the RMS Bot. Reply with your feedback in this format: \n`Feedback for Alex Rivera: He did really well on React but lacks Kubernetes. Score: 85/100. Verdict: HIRE.`"
                    )

        # 2. Handle Interactive Block Actions (Button Clicks)
        elif req.type == "interactive":
            payload = req.payload
            actions = payload.get("actions", [])
            user_name = payload["user"]["username"]
            channel_id = payload["container"]["channel_id"]
            message_ts = payload["container"]["message_ts"]
            original_blocks = payload["message"]["blocks"]
            
            if actions:
                action = actions[0]
                action_id = action["action_id"]
                val = action["value"]
                
                print(f"[Slack button click] Action: {action_id}, Value: {val} clicked by @{user_name}")
                
                if action_id in ["btn_shortlist", "btn_disqualify"]:
                    candidate_id = int(val.split("_")[1])
                    status = "Shortlisted" if action_id == "btn_shortlist" else "Disqualified"
                    
                    # Update database status
                    database.update_candidate_status(candidate_id, status)
                    cand = database.get_candidate(candidate_id)
                    
                    # Modify blocks to remove buttons and show confirmation
                    updated_blocks = original_blocks[:-1] # Remove action buttons block
                    updated_blocks.append({
                        "type": "context",
                        "elements": [
                            {
                                "type": "mrkdwn",
                                "text": f"{'✅ Shortlisted' if status == 'Shortlisted' else '❌ Disqualified'} by *@{user_name}* via Slack Actions."
                            }
                        ]
                    })
                    
                    # Update Slack message in place
                    slack_web_client.chat_update(
                        channel=channel_id,
                        ts=message_ts,
                        blocks=updated_blocks,
                        text=f"Candidate {cand['name']} status updated to {status}."
                    )
                    
            # Send immediate response
            client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
            return
            
        # Send default socket response
        client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
    except Exception as ex:
        print(f"Error handling Slack Socket Event: {ex}")

def process_slack_feedback(text: str, slack_user_id: str, channel: str):
    """
    Utility task that queries LLM to parse Slack chat text and registers feedback in DB.
    """
    try:
        # Parse feedback
        parsed = llm_engine.parse_slack_feedback(text)
        
        # Search candidate by matching name
        candidates = database.get_all_candidates()
        matched_candidate = None
        
        # Simple string heuristics to find candidate
        for c in candidates:
            # Check if name is in the feedback text
            first_name = c["name"].split()[0].lower()
            last_name = c["name"].split()[-1].lower()
            if first_name in text.lower() or last_name in text.lower():
                matched_candidate = c
                break
                
        if matched_candidate:
            database.insert_feedback(
                candidate_id=matched_candidate["id"],
                interviewer_name=parsed["interviewer_name"] if parsed["interviewer_name"] != "Interviewer" else f"Slack User @{slack_user_id}",
                verdict=parsed["verdict"],
                score=parsed["score"],
                comments=parsed["comments"],
                slack_user_id=slack_user_id
            )
            
            # Post success confirmation
            msg = f"🎉 *Feedback logged successfully!*\n*Candidate:* {matched_candidate['name']}\n*Verdict:* `{parsed['verdict']}` | *Score:* `{parsed['score']}%`\n*AI parsed comments:* {parsed['comments']}"
            slack_web_client.chat_postMessage(channel=channel, text=msg)
            
            # Update candidate status if HIRE
            if parsed["verdict"] == "HIRE" and matched_candidate["status"] == "Screened":
                database.update_candidate_status(matched_candidate["id"], "Shortlisted")
        else:
            slack_web_client.chat_postMessage(
                channel=channel, 
                text="❌ Could not match candidate name from your feedback text in database candidates table. Please mention candidate's full name."
            )
    except Exception as e:
        print(f"Error processing slack feedback thread: {e}")
        slack_web_client.chat_postMessage(channel=channel, text=f"❌ Error parsing feedback: {str(e)}")

# --- Thread Runner ---

def start_slack_socket_bot():
    """
    Launches Socket Mode client in a background daemon thread
    """
    if not Config.is_slack_configured():
        return
        
    def run_bot():
        try:
            # Register event listener
            slack_socket_client.socket_mode_requests_listeners.append(handle_socket_event)
            slack_socket_client.connect()
            print("Slack Socket Mode listener connected and listening...")
            
            # Block thread
            from threading import Event
            Event().wait()
        except Exception as e:
            print(f"Slack Socket Mode execution error: {e}")
            
    threading.Thread(target=run_bot, daemon=True).start()

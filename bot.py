import discord
from discord.ext import tasks
import time
import os
from collections import defaultdict

# --- CONFIGURATION ---

# **IMPORTANT: REPLACE with your actual bot token**
BOT_TOKEN = "YOUR_DISCORD_BOT_TOKEN_HERE"

# The ID of the category you want to manage
TARGET_CATEGORY_ID = 1433853828641591418

# Slowmode mapping (Active Count -> Slowmode Seconds)
# Note: The 'off' setting is 0 seconds
SLOWMODE_MAP = {
    "VERY_ACTIVE": 15,
    "HIGH_ACTIVE": 10,
    "MODERATE_ACTIVE": 5,
    "LOW_ACTIVE": 3,
    "BARELY_ACTIVE": 1,
    "INACTIVE": 0  # 0 means 'off'
}

# The time window (in seconds) to check for messages
ACTIVITY_WINDOW_SECONDS = 60 

# Message count thresholds for activity levels within the ACTIVITY_WINDOW_SECONDS
ACTIVITY_THRESHOLDS = {
    "VERY_ACTIVE": 20,    # 20+ messages in 60s -> 15s slowmode
    "HIGH_ACTIVE": 15,    # 15+ messages in 60s -> 10s slowmode
    "MODERATE_ACTIVE": 10,   # 10+ messages in 60s -> 5s slowmode
    "LOW_ACTIVE": 5,      # 5+ messages in 60s -> 3s slowmode
    "BARELY_ACTIVE": 3,   # 3+ messages in 60s -> 1s slowmode
    "INACTIVE": 2         # 2 or fewer messages in 60s -> 0s slowmode (off)
}

# The interval (in seconds) for the bot to check and adjust slowmode
CHECK_INTERVAL_SECONDS = 30

# --- BOT SETUP ---

intents = discord.Intents.default()
intents.messages = True
intents.message_content = True # Required for listening to messages

client = discord.Client(intents=intents)

# Dictionary to store message timestamps: 
# {channel_id: [timestamp1, timestamp2, ...]}
channel_activity = defaultdict(list)


# --- EVENT HANDLERS ---

@client.event
async def on_ready():
    """Bot initialization and starts the periodic check."""
    print(f'Logged in as {client.user} (ID: {client.user.id})')
    # Start the background task to periodically adjust slowmode
    if not adjust_slowmode.is_running():
        adjust_slowmode.start()

@client.event
async def on_message(message):
    """Records the timestamp of every message in the tracked category."""
    # Ignore messages from the bot itself
    if message.author == client.user:
        return

    # Check if the channel is within the target category
    if message.channel.category_id == TARGET_CATEGORY_ID:
        current_time = time.time()
        channel_activity[message.channel.id].append(current_time)


# --- BACKGROUND TASK ---

@tasks.loop(seconds=CHECK_INTERVAL_SECONDS)
async def adjust_slowmode():
    """Periodically cleans up old timestamps and adjusts slowmode for all channels."""
    
    # 1. CLEANUP & COUNT
    current_time = time.time()
    
    # Get the target category object
    target_category = client.get_channel(TARGET_CATEGORY_ID)
    if not target_category:
        print(f"ERROR: Could not find category with ID {TARGET_CATEGORY_ID}")
        return

    # Get only the text channels within that category
    target_channels = [c for c in target_category.channels if isinstance(c, discord.TextChannel)]

    for channel in target_channels:
        channel_id = channel.id
        
        # Remove timestamps older than the activity window
        # We only keep timestamps that are newer than (current_time - ACTIVITY_WINDOW_SECONDS)
        channel_activity[channel_id] = [
            ts for ts in channel_activity[channel_id] 
            if ts >= current_time - ACTIVITY_WINDOW_SECONDS
        ]

        # Get the current activity count
        active_count = len(channel_activity[channel_id])
        current_slowmode = channel.slowmode_delay
        
        # 2. DETERMINE NEW SLOWMODE
        
        new_slowmode = 0 # Default to off
        
        if active_count >= ACTIVITY_THRESHOLDS["VERY_ACTIVE"]:
            new_slowmode = SLOWMODE_MAP["VERY_ACTIVE"]
        elif active_count >= ACTIVITY_THRESHOLDS["HIGH_ACTIVE"]:
            new_slowmode = SLOWMODE_MAP["HIGH_ACTIVE"]
        elif active_count >= ACTIVITY_THRESHOLDS["MODERATE_ACTIVE"]:
            new_slowmode = SLOWMODE_MAP["MODERATE_ACTIVE"]
        elif active_count >= ACTIVITY_THRESHOLDS["LOW_ACTIVE"]:
            new_slowmode = SLOWMODE_MAP["LOW_ACTIVE"]
        elif active_count >= ACTIVITY_THRESHOLDS["BARELY_ACTIVE"]:
            new_slowmode = SLOWMODE_MAP["BARELY_ACTIVE"]
        else: # active_count is 2 or less (INACTIVE, as per your request)
            new_slowmode = SLOWMODE_MAP["INACTIVE"]

        # 3. APPLY CHANGE IF NEEDED
        
        # Only update if the slowmode actually needs to change
        if new_slowmode != current_slowmode:
            print(f"Adjusting slowmode for #{channel.name}: {active_count} msgs in {ACTIVITY_WINDOW_SECONDS}s. Changing from {current_slowmode}s to {new_slowmode}s.")
            try:
                # set_slowmode_delay is an async operation
                await channel.edit(slowmode_delay=new_slowmode)
            except discord.Forbidden:
                print(f"PERMISSION ERROR: Bot cannot set slowmode for #{channel.name}. Check permissions!")
            except Exception as e:
                print(f"An unexpected error occurred while editing #{channel.name}: {e}")
        # else:
            # print(f"No change needed for #{channel.name}. Current: {current_slowmode}s, Count: {active_count}")


# --- RUN BOT ---
try:
    client.run(BOT_TOKEN)
except discord.LoginFailure:
    print("\n\nERROR: Invalid Bot Token. Please check the BOT_TOKEN variable.")
except Exception as e:
    print(f"\n\nAn error occurred while running the bot: {e}")
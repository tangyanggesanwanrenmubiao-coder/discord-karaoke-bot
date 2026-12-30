import os
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user}")

@bot.tree.command(name="join", description="ボイスチャンネルに参加")
async def join(interaction: discord.Interaction):
    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message("先にボイスチャンネルへ入ってね。", ephemeral=True)
        return
    channel = interaction.user.voice.channel
    if interaction.guild.voice_client:
        await interaction.guild.voice_client.move_to(channel)
    else:
        await channel.connect()
    await interaction.response.send_message(f"{channel.name} に参加したよ！")

@bot.tree.command(name="play", description="利用許可のある音源URLを再生")
@app_commands.describe(url="利用許可のある音声ファイルまたはストリームのURL")
async def play(interaction: discord.Interaction, url: str):
    vc = interaction.guild.voice_client if interaction.guild else None
    if not vc:
        await interaction.response.send_message("先に /join を実行してね。", ephemeral=True)
        return
    if not url.startswith("https://"):
        await interaction.response.send_message("https:// から始まるURLを入力してね。", ephemeral=True)
        return
    await interaction.response.defer()
    try:
        if vc.is_playing():
            vc.stop()
        source = discord.FFmpegPCMAudio(url, before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5")
        vc.play(source)
        await interaction.followup.send("音源を再生するよ！")
    except Exception as e:
        await interaction.followup.send(f"再生できなかったよ: {e}")

@bot.tree.command(name="stop", description="再生を停止")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and vc.is_playing():
        vc.stop()
        await interaction.response.send_message("停止したよ。")
    else:
        await interaction.response.send_message("今は再生していないよ。", ephemeral=True)

@bot.tree.command(name="leave", description="ボイスチャンネルから退出")
async def leave(interaction: discord.Interaction):
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc:
        await vc.disconnect()
        await interaction.response.send_message("退出したよ。")
    else:
        await interaction.response.send_message("ボイスチャンネルにいないよ。", ephemeral=True)

bot.run(TOKEN)

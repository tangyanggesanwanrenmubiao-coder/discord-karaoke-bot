import os
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN が設定されていません")

bot = commands.Bot(
    command_prefix="!",
    intents=discord.Intents.default()
)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"ログイン成功: {bot.user}")

@bot.tree.command(name="join", description="ボイスチャンネルに参加")
async def join(interaction: discord.Interaction):
    if not interaction.user.voice:
        await interaction.response.send_message(
            "先にボイスチャンネルに入ってね！",
            ephemeral=True
        )
        return

    channel = interaction.user.voice.channel
    vc = interaction.guild.voice_client

    if vc:
        await vc.move_to(channel)
    else:
        await channel.connect()

    await interaction.response.send_message("参加したよ！")

@bot.tree.command(name="play", description="許可された音源を再生")
@app_commands.describe(url="音源のURL")
async def play(interaction: discord.Interaction, url: str):
    vc = interaction.guild.voice_client

    if not vc:
        await interaction.response.send_message(
            "先に /join を実行してね！",
            ephemeral=True
        )
        return

    if not url.startswith("https://"):
        await interaction.response.send_message(
            "HTTPSのURLを入力してね。",
            ephemeral=True
        )
        return

    await interaction.response.send_message(
        "再生機能は次の設定で完成させるよ！"
    )

@bot.tree.command(name="stop", description="再生停止")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client

    if vc and vc.is_playing():
        vc.stop()

    await interaction.response.send_message("停止したよ！")

@bot.tree.command(name="leave", description="退出")
async def leave(interaction: discord.Interaction):
    vc = interaction.guild.voice_client

    if vc:
        await vc.disconnect()

    await interaction.response.send_message("退出したよ！")

bot.run(TOKEN)

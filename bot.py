import asyncio
import os
from collections import defaultdict, deque
from urllib.parse import urlparse

import discord
from discord import app_commands
from discord.ext import commands
from aiohttp import web

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)
queues = defaultdict(deque)
now_playing = {}

def valid_audio_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and bool(parsed.netloc)

async def play_next(guild_id: int, text_channel):
    guild = bot.get_guild(guild_id)
    if not guild or not guild.voice_client:
        return
    vc = guild.voice_client
    if vc.is_playing() or vc.is_paused():
        return
    if not queues[guild_id]:
        now_playing.pop(guild_id, None)
        return
    title, url = queues[guild_id].popleft()
    now_playing[guild_id] = title
    source = discord.FFmpegPCMAudio(
        url,
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
        options="-vn"
    )
    def after_play(error):
        if error:
            print(f"Playback error in guild {guild_id}: {error}")
        bot.loop.call_soon_threadsafe(
            lambda: asyncio.create_task(play_next(guild_id, text_channel))
        )
    vc.play(source, after=after_play)
    await text_channel.send(f"🎤 再生中：**{title}**")

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Logged in as {bot.user} (slash commands synced)")

@bot.tree.command(name="join", description="ボイスチャンネルに参加")
async def join(interaction: discord.Interaction):
    if not interaction.guild or not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message("先にボイスチャンネルへ入ってね。", ephemeral=True)
        return
    channel = interaction.user.voice.channel
    vc = interaction.guild.voice_client
    if vc:
        await vc.move_to(channel)
    else:
        await channel.connect()
    await interaction.response.send_message(f"🔊 **{channel.name}** に参加したよ！")

@bot.tree.command(name="play", description="利用許可のある音源URLをキューに追加")
@app_commands.describe(title="曲名", url="利用許可のあるHTTPS音声ファイル／ストリームURL")
async def play(interaction: discord.Interaction, title: str, url: str):
    if not interaction.guild:
        await interaction.response.send_message("サーバー内で使ってね。", ephemeral=True)
        return
    if not valid_audio_url(url):
        await interaction.response.send_message("HTTPSの音声URLを入力してね。", ephemeral=True)
        return
    vc = interaction.guild.voice_client
    if not vc:
        await interaction.response.send_message("先に /join を実行してね。", ephemeral=True)
        return
    await interaction.response.defer()
    gid = interaction.guild.id
    queues[gid].append((title[:100], url))
    position = len(queues[gid]) + (1 if vc.is_playing() else 0)
    await interaction.followup.send(f"➕ **{title[:100]}** をキューに追加したよ（待ち順：{position}）")
    if not vc.is_playing() and not vc.is_paused():
        await play_next(gid, interaction.channel)

@bot.tree.command(name="skip", description="再生中の曲をスキップ")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client if interaction.guild else None
    if vc and (vc.is_playing() or vc.is_paused()):
        vc.stop()
        await interaction.response.send_message("⏭️ スキップしたよ！")
    else:
        await interaction.response.send_message("今は再生していないよ。", ephemeral=True)

@bot.tree.command(name="queue", description="曲の待ち順を表示")
async def queue_cmd(interaction: discord.Interaction):
    gid = interaction.guild.id if interaction.guild else 0
    lines = []
    if gid in now_playing:
        lines.append(f"🎶 再生中：{now_playing[gid]}")
    lines.extend(f"{i}. {title}" for i, (title, _) in enumerate(list(queues[gid])[:15], 1))
    await interaction.response.send_message("\n".join(lines) if lines else "キューは空だよ。")

@bot.tree.command(name="stop", description="再生を停止してキューを空にする")
async def stop(interaction: discord.Interaction):
    gid = interaction.guild.id if interaction.guild else 0
    vc = interaction.guild.voice_client if interaction.guild else None
    queues[gid].clear()
    now_playing.pop(gid, None)
    if vc:
        vc.stop()
    await interaction.response.send_message("⏹️ 停止してキューを空にしたよ。")

@bot.tree.command(name="leave", description="ボイスチャンネルから退出")
async def leave(interaction: discord.Interaction):
    gid = interaction.guild.id if interaction.guild else 0
    vc = interaction.guild.voice_client if interaction.guild else None
    queues[gid].clear()
    now_playing.pop(gid, None)
    if vc:
        await vc.disconnect()
        await interaction.response.send_message("👋 退出したよ。")
    else:
        await interaction.response.send_message("ボイスチャンネルにいないよ。", ephemeral=True)

@bot.tree.command(name="help", description="使い方を表示")
async def help_cmd(interaction: discord.Interaction):
    embed = discord.Embed(title="🎤 カラオケBotの使い方", color=discord.Color.blurple())
    embed.description = (
        "/join — VCに参加\n"
        "/play title url — 音源をキューに追加\n"
        "/skip — 次の曲へ\n"
        "/queue — 待ち順を表示\n"
        "/stop — 再生停止・キュー削除\n"
        "/leave — VCから退出"
    )
    embed.set_footer(text="利用許可のある音源URLを使ってね。")
    await interaction.response.send_message(embed=embed)

async def health(request):
    return web.Response(text="karaoke bot is running")

async def start_health_server():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/healthz", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000")))
    await site.start()

async def main():
    await start_health_server()
    async with bot:
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())

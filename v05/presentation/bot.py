import discord
from discord.ext import commands


class CNU_NOTICE_BOT(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents = intents)
        
    
    async def setup_hook(self):
        @self.tree.command
        async def main():
            pass
    
        
        

        await self.tree.sync()
    
    async def on_ready(self):
        print(f"Logged in as {self.user}\nid = {self.user.id}")


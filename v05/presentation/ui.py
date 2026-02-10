import discord

from v05.models import Notice, ImportantNotice

from v05.services.get_content import get_content
from v05.services.get_list import get_notice,get_new,get_scrap
from v05.services.reset import reset
from v05.services.manage_scrap import make_scrap,dismiss_scrap, is_scrap

from v05.config import settings_com


VIEW_TIMEOUT_SEC = 600



def truncate_label(s: str, max_len: int=50)->str:
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[:max_len-1].rstrip()+"..."



class MainView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.list_url=settings_com.base_url
    
    @discord.ui.button(label="공지 확인", style=discord.ButtonStyle.primary)
    async def load_page1(self, interaction:discord.Interaction, button:discord.ui.Button):
        await interaction.response.defer(thinking=True)
        result = get_new(self.list_url)
        
        if not result:
            view = MainView()
            await interaction.followup.send(content="새 공지가 없습니다.",view=view)
            return
        
        view = NoticeListView(result)
        await interaction.followup.send(
            content=f"✅ 동기화 완료: {len(result)} 개의 새 공지가 있습니다."+"\n\n**새 공지 목록**"
            ,view=view
            )
    
    @discord.ui.button(label="최근 공지",style=discord.ButtonStyle.secondary)
    async def recent_notice(self, interaction: discord.Interaction,button:discord.ui.Button):
        await interaction.response.defer(thinking=True)
        items = get_notice()
        items.sort(key=lambda x: x.date)
        view = NoticeListView(items)
        await interaction.followup.send(content=f"**최근 공지 목록** (총 {len(items)} 개)",view=view)

    @discord.ui.button(label="스크랩 목록", style=discord.ButtonStyle.success)
    async def scrapped(self, interaction:discord.Interaction, button:discord.ui.Button):
        await interaction.response.defer(thinking=True)
        items = get_scrap()
        items.sort(key=lambda x:x.date)
        view = NoticeListView(items)
        await interaction.followup.send(content=f"**스크랩(중요 공지) 목록** (총 {len(items)} 개)",view=view)

    @discord.ui.button(label="공지 초기화", style=discord.ButtonStyle.danger)
    async def reset(self, interaction:discord.Interaction,button:discord.ui.Button):
        reset()
        view = MainView()
        await interaction.response.edit_message(content="공지 목록을 초기화합니다.", view=view)



class NoticeListView(discord.ui.View):
    def __init__(
            self,
            items:list[Notice]|list[ImportantNotice] =[]
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)

        self.items=items

        if not self.items:
            print("DB가 비었습니다.")
            


        for item in self.items:
            self.add_item(NoticeButton(item))
        self.add_item(BackToMenuButton())
        


class NoticeButton(discord.ui.Button):
    def __init__(
            self,
            item:Notice|ImportantNotice
    ):
        super().__init__(
            style=discord.ButtonStyle.primary,
            label=truncate_label(item.title),
        )
        self.item=item
    
    async def callback(self,interaction:discord.Interaction):
        await interaction.response.defer(thinking=True)

        if isinstance(self.item,Notice):
            self.content = get_content(self.item.url)
        else:
            self.content = self.item.content

        message = (
            f"**공지제목**: {truncate_label(self.item.title)}\n"
            f"**등록일**: {self.item.date}\n"
            f"**URL**: {self.item.url}\n\n"
        ) + self.content

        view = NoticeContentView(
            self.item,
            self.content
        )

        await interaction.followup.send(message, view=view)



class BackToMenuButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.secondary, label="메인으로")
    
    async def callback(self, interaction: discord.Interaction):
        view = MainView()
        await interaction.response.edit_message(
            content="📌 **CNU 학사공지 봇 패널** (10분 후 만료)\n원하는 버튼을 눌러주세요.",
            view=view
        )


class NoticeContentView(discord.ui.View):
    def __init__(
            self,
            item:Notice|ImportantNotice,
            content:str
    ):
        super().__init__(timeout=VIEW_TIMEOUT_SEC)
        self.item = item
        self.content = content
        self.is_scrapped = is_scrap(item)

        self.add_item(ScrapToggleButton(self.item, self.content, self.is_scrapped))
        self.add_item(BackToMenuButton())



class ScrapToggleButton(discord.ui.Button):
    def __init__(
            self, 
            item: Notice|ImportantNotice, 
            content: str,
            is_scrapped:bool
            ):
        super().__init__(
            style=discord.ButtonStyle.success if not is_scrapped else discord.ButtonStyle.danger,
            label="스크랩" if not is_scrapped else "스크랩해제",
        )
        self.item = item
        self.content = content
        self.is_scrapped = is_scrapped
    
    async def callback(self, interaction: discord.Interaction):

        if self.is_scrapped : 
            dismiss_scrap(self.item)
            view = MainView()
            await interaction.response.edit_message(
                content="**스크랩 해제되었습니다.**",
                view=view
            )
        else : 
            make_scrap(self.item, self.content)
            view = MainView()
            await interaction.response.edit_message(
                content="**스크랩되었습니다.**",
                view=view
            )
        


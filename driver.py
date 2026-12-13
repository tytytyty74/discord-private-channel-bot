import asyncio
import json
import os
from shutil import move
import typing
from typing import Literal, cast


import discord
from discord.ext import commands
import sys
from git import GitCommandError, Remote, Repo

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

locks: dict[int, asyncio.Lock] = {}

bot = commands.Bot(command_prefix="private ", intents=intents, help_command=None)

config_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'configs')
os.makedirs(config_dir, exist_ok=True)
repo = Repo.init(os.path.dirname(os.path.abspath(__file__)))


@bot.command()
async def help(ctx: commands.Context[commands.Bot]):
    embed = discord.Embed(
        title="Bot Help Menu",
        description="Here is a list of available commands:",
        color=discord.Color.blue()
    )
    _ = embed.add_field(name="private create_member_channels", value="Initializes all private channels for the server.", inline=False)
    _ = embed.add_field(name="private add @Member|Role", value="Adds access to a member or role to every private channel current and future.", inline=False)
    _ = embed.add_field(name="private remove @Member|Role", value="Removes access to a member or role to every private channel current and future.", inline=False)
    _ = embed.add_field(name="private clear @Member|Role", value="Clears access to a member or role to every private channel current and future.", inline=False)
    _ = embed.add_field(name="private blacklist_add @Member", value="blacklists a member from having a private channel (channel is not deleted automatically).", inline=False)
    _ = embed.add_field(name="private blacklist_remove @Member", value="removes a member from the blacklist (channel is not created automatically, run create_member_channels).", inline=False)
    _ = embed.add_field(name="On join behavior", value="Creates a new private channel for the member.", inline=False)

    
    await ctx.send(embed=embed)
pass

def fixStructure(guild: discord.Guild):
    guild_id = guild.id
    if os.path.isfile(f'{config_dir}/{guild_id}'):
        os.rename(f'{config_dir}/{guild_id}', f'{config_dir}/temp.conf')
        os.mkdir(f'{config_dir}/{guild_id}')
        os.rename(f'{config_dir}/temp.conf', f'{config_dir}/{guild_id}/perms.conf')
    pass
pass

def get_permissions(guild: discord.Guild):
    guild_id = guild.id
    guild_config: dict[str, dict[str,tuple[str,bool]]|list[str]]
    fixStructure(guild)
    try:
        with open(f'{config_dir}/{guild_id}/perms.conf', 'r') as f:
            guild_config = json.load(f) # pyright: ignore[reportAny]
        pass
    except: 
        guild_config = {}
        guild_config['perms'] = {}
        guild_config['blacklist'] = []
    pass
    perms: dict[str,tuple[str,bool]] = cast(dict[str,tuple[str,bool]], guild_config['perms'])

    for id, val in perms.items():
        target_type, state = val
        if target_type == 'Member': 
            target = guild.get_member(int(id))
        else: 
            target = guild.get_role(int(id))
        pass

        if target is None: continue
        
        yield target, state 
    pass
pass

async def add_remove_clear_driver(ctx: commands.Context[commands.Bot], target: discord.Member|discord.Role, state: bool|None):
    if ctx.guild is None:
        _ = await ctx.send('command not supported here')
        return
    pass

    guild_id = ctx.guild.id
    if locks.get(guild_id) is None:
        locks[guild_id] = asyncio.Lock()
    pass

    async with locks[guild_id]:
        print(f'add remove clear {state} in {ctx.guild.name} for {target.name}')

        try:
            fixStructure(ctx.guild)
            with open(f'{config_dir}/{guild_id}/perms.conf', 'r') as f:
                guild_config = json.load(f) # pyright: ignore[reportAny]
            pass
        except:
            guild_config = {}
            guild_config = {}
            guild_config['perms'] = {}
            guild_config['blacklist'] = []
        pass

        target_type = 'Member' if type(target) is discord.Member else 'Role'

        if state is not None: 
            guild_config[str(target.id)] = [target_type, state]
        else:
            guild_config.pop(str(target.id), None)
        pass


        try:
            fixStructure(ctx.guild)
            with open(f'{config_dir}/{guild_id}/perms.conf', 'w') as f:
                json.dump(guild_config, f)
            pass
        except Exception as e:
            print(e)
            _ = await ctx.send('critical error occured during execution')
            return
        pass

        for channel in get_all_channels(ctx.guild):
            if state is not None:
                overwrites = channel.overwrites_for(target)
                overwrites.view_channel = state
            else:
                overwrites = None
            pass

            await channel.set_permissions(target, overwrite=overwrites)
        pass

        _ = await ctx.send('done')
        print('done')
pass

@bot.command()
@commands.has_permissions(administrator = True)
async def update(ctx: commands.Context[commands.Bot]):
    await ctx.send("attempting update")
    origin: Remote=repo.remotes.origin
    try:
        origin.pull()
    except GitCommandError as e:
        print(f"pull failed: {e.stderr}")
        await ctx.send("update failed")
        return
    pass
    await ctx.send("update succeeded, restarting now")
    await bot.close()
    os.execv(sys.executable, ['python3'] + sys.argv)
    
pass

@bot.command()
@commands.has_permissions(administrator=True)
async def add(ctx: commands.Context[commands.Bot], target: commands.Greedy[typing.Union[discord.Member, discord.Role]]):
    for i in target:
        await add_remove_clear_driver(ctx, i, True)
pass

@bot.command()
@commands.has_permissions(administrator=True)
async def remove(ctx: commands.Context[commands.Bot], target: commands.Greedy[typing.Union[discord.Member, discord.Role]]):
    for i in target:
        await add_remove_clear_driver(ctx, i, False)
pass

@bot.command()
@commands.has_permissions(administrator=True)
async def clear(ctx: commands.Context[commands.Bot], target: commands.Greedy[typing.Union[discord.Member, discord.Role]]):
    for i in target:
        await add_remove_clear_driver(ctx, i, None)
pass

async def blacklist_add_remove_driver(ctx: commands.Context[commands.Bot], target: discord.Member, op: Literal['add','remove']):
    if ctx.guild is None:
        _ = await ctx.send('command not supported here')
        return
    pass

    guild_id = ctx.guild.id
    if locks.get(guild_id) is None:
        locks[guild_id] = asyncio.Lock()
    pass

    async with locks[guild_id]:
        print(f'blacklist in {ctx.guild.name} for {target.name}')

        try:
            fixStructure(ctx.guild)
            with open(f'{config_dir}/{guild_id}/perms.conf', 'r') as f:
                guild_config = json.load(f) # pyright: ignore[reportAny]
            pass
        except:
            guild_config = {}
            guild_config = {}
            guild_config['perms'] = {}
            guild_config['blacklist'] = []
        pass
        
        blacklist: list[str] = guild_config['blacklist']

        if op == 'add':
            if str(target.id) not in blacklist:
                blacklist.append(str(target.id))
            else:
                _ = await ctx.send(f'{target.name} already blacklisted')
                return
            pass
        else:
            if str(target.id) in blacklist:
                blacklist.remove(str(target.id))
            else:
                _ = await ctx.send(f'{target.name} is not blacklisted')
                return
            pass
        pass

        try:
            fixStructure(ctx.guild)
            with open(f'{config_dir}/{guild_id}/perms.conf', 'w') as f:
                json.dump(guild_config, f)
            pass
        except Exception as e:
            print(e)
            _ = await ctx.send('critical error occured during execution')
            return
        pass

        _ = await ctx.send('done')
        print('done')
    pass
pass

@bot.command()
@commands.has_permissions(administrator=True)
async def blacklist_add(ctx: commands.Context[commands.Bot], targets: commands.Greedy[discord.Member]):
    for target in targets:
        await blacklist_add_remove_driver(ctx, target, 'add')
    pass
pass

async def blacklist_remove(ctx: commands.Context[commands.Bot], targets: commands.Greedy[discord.Member]):
    for target in targets:
        await blacklist_add_remove_driver(ctx, target, 'remove')
    pass
pass

def get_blacklist(guild_id:int) -> list[str]:
    try:
        with open(f'{config_dir}/{guild_id}', 'r') as f:
            guild_config = json.load(f) # pyright: ignore[reportAny]
        pass
    except:
        guild_config = {}
        guild_config['perms'] = {}
        guild_config['blacklist'] = []
    pass

    return guild_config['blacklist']
pass


def get_channel_name(member: discord.Member):
    return f'{member.name}-private'.lower().replace(' ', '-')
pass

def get_all_channels(guild: discord.Guild):
    for i in range(1,501):
        category = discord.utils.get(guild.channels, name=f"private-channels-{i}")
        if category is None: continue
        if type(category) is not discord.CategoryChannel:
            print(f'channel "private-channels-{i}" is not a category')
            break
        pass
        
        for channel in category.channels: yield channel
    pass
pass
    
def get_all_channel_member_ids(guild: discord.Guild):
    channel_member_ids: list[str] = []
    
    for channel in get_all_channels(guild): 
        if (type(channel) in [discord.VoiceChannel, discord.CategoryChannel]) \
                or (type(cast(discord.TextChannel, channel).topic) is not str) \
                or not cast(str, cast(discord.TextChannel, channel).topic).strip().isdigit():
            print(f'channel {channel.name} has invalid topic')
            continue
        pass

        channel_member_ids.append(cast(str, cast(discord.TextChannel,channel).topic))
    pass

    return channel_member_ids
pass

def get_all_channel_names(guild: discord.Guild):
    channel_names: list[str] = []
    
    for channel in get_all_channels(guild): channel_names.append(channel.name)

    return channel_names
pass


async def get_category(guild: discord.Guild, idx:int=1):
    category = discord.utils.get(guild.channels, name=f"private-channels-{idx}")

    if category is None:
        print(f'creating category "private-channels-{idx}')
        category = await guild.create_category(f'private-channels-{idx}') 
    pass

    if type(category) is not discord.CategoryChannel:
        print(f'channel "private-channels-{idx}" is not a category')
        return None
    pass

    return category
pass


@bot.event
async def on_member_join(member: discord.Member):
    id = member.guild.id
    if locks.get(id) is None:
        locks[id] = asyncio.Lock()
    pass
    async with locks[id]:
        print(f'member joined in {member.guild.name}')

        if str(member.id) in get_blacklist(id):
            print(f'member {member.name} blacklisted')
            return
        pass

        if str(member.id) in get_all_channel_member_ids(member.guild): 
            print(f'member {member.name} already has channel')
            return
        pass

        category = await get_category(member.guild)
        if category is None: return

        while len(category.channels) > 49:
            category = await get_category(member.guild, int(category.name.rsplit('-', 1)[1]) + 1)
            if category is None: return
        pass


        await create_channel(category, member)

        print('done')
    pass
pass


@bot.command()
@commands.has_permissions(administrator=True)
async def create_member_channels(ctx: commands.Context[commands.Bot]):
    if ctx.guild is None:
        print('guild cannot be none')
        return
    pass

    id = ctx.guild.id
    if locks.get(id) is None:
        locks[id] = asyncio.Lock()
    pass

    async with locks[id]:
        print(f'received create command from {ctx.guild.name}')


        category = await get_category(ctx.guild)
        if category is None: return

        member_list = ctx.guild.members

        channel_list = get_all_channel_names(ctx.guild) 
        
        blacklist = get_blacklist(id)


        for member in member_list:
            if member.bot: continue
            print(f'checking {member.name}')
            
            if str(member.id) in channel_list or str(member.id) in blacklist: continue
            

            while len(category.channels) > 49:
                category = await get_category(ctx.guild, int(category.name.rsplit('-', 1)[1]) + 1)
                if category is None: return
            pass

            await create_channel(category, member)
            channel_list.append(get_channel_name(member))

        pass

        _ = await ctx.send('done')
        print('done')
    pass
pass


async def create_channel(category: discord.CategoryChannel, member:discord.Member):
    print(f'creating channel for {member.name} in {category.name} in {category.guild.name}')
    guild = category.guild

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),

        member: discord.PermissionOverwrite(view_channel=True),

        guild.me: discord.PermissionOverwrite(view_channel=True),
    }

    for target, state in get_permissions(guild):
        overwrites[target] = discord.PermissionOverwrite(view_channel=state)
    pass


    _ = await guild.create_text_channel(
        name=get_channel_name(member),
        overwrites=overwrites, # pyright: ignore[reportArgumentType]
        category=category,
        topic=str(member.id)
    )
    print('channel created')
pass


if __name__ == '__main__':
    with open('./token', 'r') as f:
        bot.run(f.read())
        
    


"""The window's words: what easy.py, setup.py and merge.py say, in the words of somebody who sees this for the first time. Only the window uses it; the
console and the log keep their own text. A sentence that is not here (or was changed there) is shown as it is, so nothing can get lost.
tests\\test_words.py looks that every sentence on the left still exists."""
import re

# what is said: (the sentence, or a pattern with groups) -> the words in the window; a list = [(line, tone)]
SAY = [(re.compile(a, re.S), b) for a, b in (
    # uninstall
    (r'Removes Leonida Outfitters and puts back every file it replaced\. .*', 'This removes the mod and puts your original game files back.'),
    (r'IMPORTANT: first take the added pieces off your character.*', [('Start the game and take off all clothes from this mod.', 'step'), ('Save your game, then close it.', 'step'),
        ('Clothes from the mod disappear from your save once you play and save without it. The game\'s own clothes stay.', None), ('If you install the mod again, you have to get them again.', None)]),
    (r'\s*Kept: your settings \(WardrobeStudio\.ini and the other files the plugin wrote\)(.*)', r'Your settings stay, in case you come back\1'),
    # the mod loader
    (r'\s*There is no mod loader in this folder yet:\n\s*(.*)', r'This mod needs a mod loader, and there is none here yet:' + '\n' + r'\1'),
    (r'Leonida Outfitters needs one to load: the file (\S+), or VISE (\S+) beside .*', r'A mod loader is a small program that lets the game load mods. You need one of these two: \1, or VISE \2.'),
    (r'It is not part of this download; get it from your mod loader\'s page\. (.*)', r'It is a separate download. \1'),
    (r'\s*Mod loader: \S+', []),
    # the game folder
    (r'Game folder: not found by itself\.', 'We could not find your game. Show us the folder that holds the file game_scarlett_master.exe.'),
    # at work
    (r'They are made from your own copy of the game\. .*', 'You can cancel at any time. Your game has not been changed yet.'),
    (r'If another mod changed the same files, you are asked here\.', 'If another of your mods changes the same files, we ask you what to do.'),
    (r'\s*Putting the files in place\. Do not close this window\.', 'This takes a moment. Please keep this window open.'),
    (r'\s*Also written: .*', 'Your original files are backed up first.'),
    # another mod
    (r'\s*The other mod and Leonida Outfitters both change (.*)\. This part cannot be merged:', r'Another mod and this one both change \1. Only one of them can be used:'),
    # the end
    (r'More detail is in Install\.log, in this folder\. .*', 'Need help? Press Save a report and send us the file. Your name is not in it.'),
    (r'You answered no\.', 'You chose to stop.'),
    (r'Everything worked, and your game and mods folders were not touched\. .*', 'The mod works with your game. Nothing has been installed yet. These files would be added:'),
    (r'The test run is done and nothing was put in place\. .*', 'The mod works with your game. Nothing was installed.'),
    (r'Your add-ons are changed for (.*)\. Start the game again to see them\.', r'Your add-ons are changed. Restart the game with \1 to see them.'))]

TITLE = {'Your game': 'Finding your game', 'Uninstall': 'Before you uninstall', 'Remove these files': 'Ready to uninstall', 'Your folders': 'Finding the mod', 'Building your clothes files': 'Making your clothes',
         'These files are put in place': 'These files are added to your game', 'Putting the files in place': 'Adding them to your game', 'Changing your add-ons': 'Saving your add-ons'}

# a question: (pattern, the question, {an answer: its new words})
ASK = [(re.compile(a), q, o) for a, q, o in (
    (r'Which one do you play with\?', 'What do you start the game with?', {'Somewhere else, or another program': 'Something else'}),
    (r'Open this folder now, so you can put it in\?.*', 'Open the folder where it goes?', {'No': 'Not now'}),
    (r'Put ViceHook\.dll in, then come back here\.', 'Put ViceHook.dll in the folder', {'Go on': 'Done', 'Stop': 'Stop the install'}),
    (r'Update VISE, then come back here\.', None, {'Go on': 'Done', 'Stop': 'Stop the install'}),
    (r'Turn on Bogdy Menu or install VISE, then come back here\.', None, {'Go on': 'Done', 'Stop': 'Stop the install'}),
    (r'Choose your GTA VI game folder', 'Where is GTA VI?', {'Choose': 'Choose the folder'}),
    (r'Choose the program that runs the game', 'Which program starts your game?', {'Choose': 'Choose the program'}),
    (r'Would you like to merge the Leonida Outfitters data with (it|them)\?', 'Do you want to keep both mods? We combine the files and back up the originals.', {'Merge': 'Keep both mods', 'No': 'Stop the install'}),
    (r'Do you still use that mod\?', None, {'No': 'No, not any more'}),
    (r'Which version should the game use\?', 'Which mod should win here?', {'The other mod\'s version': 'The other mod', 'The version of Leonida Outfitters': 'Leonida Outfitters'}),
    (r'Put these files in place\?', 'Add these files to your game?', {'Yes': 'Install', 'No': 'Stop the install'}),
    (r'Change this now\?', 'Change these files?', {'Yes': 'Save changes', 'No': 'Stop'}),
    (r'The test run is done', 'It works on your PC', {'Put them in place now': 'Install it now', 'Stop here, it was only a test': 'Finish without installing'}),
    (r'Have you done that\?', 'Is that done?', {'Yes, go on': 'Yes, continue', 'No': 'Not yet'}),
    (r'Do this now\?', 'Uninstall the mod now?', {'Remove': 'Uninstall', 'No': 'Keep the mod'}))]

FILES = {'New files': 'New files', 'Files of an earlier Leonida Outfitters, updated': 'Updated files', 'Files of an earlier Leonida Outfitters that this version no longer has, removed (or the file they replaced put back)': 'Old files, removed',
         'Settings of the plugin: nothing is given for free (put back when you switch or uninstall)': 'Settings changed for this version', 'Settings of the plugin, for your add-ons': 'Settings changed for your add-ons',
         'Files of ANOTHER MOD, backed up and then replaced by one with its changes and ours': 'Combined with another mod, original backed up', 'Files of ANOTHER MOD or an install by hand, backed up and then replaced': 'Files of another mod, replaced and backed up',
         'Deleted (Leonida Outfitters added them)': 'Removed with the mod', 'Put back from the backup': 'Your original files, put back'}


def say(t, tone=None):
    """[(text, tone)] for the window."""
    for a, b in SAY:
        m = a.fullmatch(t.strip('\n') if t.strip() else t)
        if m: return b if isinstance(b, list) else [(m.expand(b), tone)]
    return [(t, tone)]


def ask(title, options):
    for a, q, o in ASK:
        if a.fullmatch((title or '').strip()): return q or title, [{**x, 'name': o.get(x['name'], x['name'])} for x in options]
    return title, options


def title(t): return TITLE.get(t, t)
def files(t): return FILES.get(t, t)

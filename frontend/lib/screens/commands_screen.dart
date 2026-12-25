import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../services/assistant_service.dart';
import '../widgets/glass_card.dart';

/// "What can I say?" - examples for every feature. Items marked safe can be tried with a tap.
class CommandsScreen extends StatelessWidget {
  const CommandsScreen({super.key});

  static const _groups = <(String, IconData, List<(String, bool)>)>[
    ('Combine steps in one sentence', Icons.account_tree, [
      ('Open notepad and type this: Hello team', false),
      ('Open notepad, type this: my notes, then open file menu and click save as and save this in name project notes', false),
      ('Open YouTube on Chrome and search amplifier song and play the second video', false),
      ('Open WPS Office and click docs and click new', false),
    ]),
    ('Study: teacher and assignments', Icons.school_outlined, [
      ('Explain binary search step by step', false),
      ('Solve the integral of x squared times e to the x', false),
      ('Dry run bubble sort for 5 2 8 1', false),
      ('Explain recursion in Roman Urdu / in Urdu / in Chinese', false),
      ('Do this assignment   (attach files with the paperclip, or copy the text first)', false),
      ('Do this assignment in Urdu, type it in front of me, save in desktop', false),
      ('Explain step 3 again   (easier)  /  Explain again from step 3', false),
      ('Start again   (the whole lesson once more)', false),
      ('Stop teaching', false),
    ]),
    ('Timetable and reminders', Icons.event_note, [
      ('Remind me at 5 pm to call my supervisor   (one time)', false),
      ('Add to my timetable at 7 am study every day', false),
      ('What is my schedule today / What is next', true),
    ]),
    ('WhatsApp (inside the app)', Icons.chat, [
      ('Open WhatsApp', true),
      ('Search <name>   (opens that chat inside WhatsApp)', false),
      ('Type this message: hello, then send', false),
      ('Message <name> saying I will be late', false),
      ('Voice call <name> / Video call <name>   (no need to open the chat first)', false),
      ('Click status / Add status / Click <name> status', false),
      ('Click channels / Open channel <channel name>', false),
      ('Click calls / Click chats', false),
      ('Show where you click   (checks the buttons)', false),
      ('Calibrate voice call / Calibrate video call   (teach me the button)', false),
    ]),
    ('Documents, WPS, Word, Excel, PowerPoint', Icons.description, [
      ('Open WPS Office / Create a spreadsheet / Create a presentation', false),
      ('Click docs / Click excel / Click ppt   (WPS home screen)', false),
      ('Start typing   (then speak, I type into the open file)', false),
      ('Type this in document: Dear sir, ...', false),
      ('Make this word bold / italic / underline / strike through', false),
      ('Select this line / Select all / Copy / Paste / Undo', false),
      ('Open file menu / Save as / Save this in name report', false),
      ('Next cell / New line / New slide / Start slideshow', false),
    ]),
    ('Icons (no words needed)', Icons.touch_app, [
      ('Click search icon / Click play icon / Click settings icon', false),
      ('Click close button / Click menu icon / Click share icon', false),
      ('Show numbers   (a number appears on every clickable thing)', false),
      ('Click number 7 / Hide numbers', false),
      ('Learn this icon as play   (hold the mouse on it first, I remember it)', false),
      ('List learned icons', false),
    ]),
    ('Small bar', Icons.picture_in_picture_alt, [
      ('Mini mode / Go small   (text box + mic, drag it anywhere)', false),
      ('Full mode / Expand yourself', false),
    ]),
    ('See and click on the screen', Icons.visibility, [
      ("What's on my screen", true),
      ('Click on Login / Double click on Documents', false),
      ('Right click on photo / Point at Settings', false),
      ('Move the mouse left / Move the mouse to the center', false),
      ('Scroll down / Scroll up', false),
    ]),
    ('Browsers, websites, music', Icons.public, [
      ('Open YouTube on Microsoft Edge', false),
      ('Open Instagram in Chrome / Open freelancing / Open Fiverr', false),
      ('Search amplifier song and play it', false),
      ('Play the second video', false),
      ('Open Spotify / Play lofi on Spotify', false),
      ('Pause / Resume / Next song', true),
    ]),
    ('Windows settings and system', Icons.settings, [
      ('Open wifi settings / bluetooth / display / sound settings', false),
      ('Turn on dark mode / Turn on light mode', false),
      ('Volume up / Volume down / Set volume to 40 / Mute', true),
      ('Brightness up / Set brightness to 60', false),
      ('Battery status / System status / What time is it', true),
      ('Take a screenshot / Lock the computer', false),
    ]),
  ];

  @override
  Widget build(BuildContext context) {
    final a = context.read<AssistantService>();
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 820),
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            const Text('What can I say?',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            const Text(
              'Everything works by voice and by typing. Tap an item with a play icon to try it.',
              style: TextStyle(color: AppColors.textDim, fontSize: 12.5),
            ),
            const SizedBox(height: 14),
            for (final g in _groups) ...[
              GlassCard(
                title: g.$1,
                icon: g.$2,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    for (final item in g.$3)
                      InkWell(
                        onTap: item.$2
                            ? () => a.sendText(item.$1.split(' / ').first)
                            : null,
                        borderRadius: BorderRadius.circular(8),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 6),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Icon(
                                item.$2
                                    ? Icons.play_circle_outline
                                    : Icons.format_quote,
                                size: 15,
                                color: item.$2
                                    ? AppColors.cyan
                                    : AppColors.textDim,
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(item.$1,
                                    style: const TextStyle(fontSize: 13)),
                              ),
                            ],
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
            ],
            const _HelpDesk(),
          ],
        ),
      ),
    );
  }
}

/// Help desk: the usual problems and how to fix them.
class _HelpDesk extends StatelessWidget {
  const _HelpDesk();

  static const _items = <(String, String)>[
    ('AIRA does not hear me',
        'Settings > Voice: try Voice engine "Instant (Windows)". Check the Microphone number (run "python -m app.voice.mic_test" in the backend folder to see the numbers). Make sure Windows allows microphone access for desktop apps.'),
    ('The voice is slow',
        'Use Voice engine Auto or Instant. In Settings choose the "Fast" model. Close heavy programs (the Metrics tab shows which ones use the most CPU).'),
    ('The red bar says "Reconnecting to the backend"',
        'The backend is not running. Open a terminal in the backend folder, activate the environment and run: python run.py'),
    ('It clicked the wrong place in WhatsApp',
        'Say "show where you click" to see each spot, then "calibrate voice call" or "calibrate video call" and hold the mouse on that icon.'),
    ('It cannot find an icon or button',
        'Say "show numbers" and then "click number 7" (use the number you see). Or hold the mouse on the icon and say "learn this icon as play"; afterwards "click play icon" works.'),
    ('Text went to the wrong window',
        'Click the window you want first, or say "open notepad" (or the app name) before typing. AIRA types into the window that is in front.'),
    ('Chrome is not installed',
        'AIRA opens your default browser instead (for example Edge) and tells you. The rest of the command continues in that browser.'),
    ('How do I stop it listening?',
        'Say "stop listening", or press the stop button next to the text box.'),
    ('How do I make AIRA small or big again?',
        'Press the Mini mode button on the Overview tab (or say "mini mode"). To return, press the expand icon on the bar or say "full mode".'),
    ('Study says the local AI is not ready',
        'The teacher and the assignment helper use a free AI that runs on your laptop (Ollama). Install it from ollama.com, then open a terminal and run: ollama pull qwen2.5:3b . It is about 2 GB, one time. After that it works without internet. A bigger model (qwen2.5:7b) is smarter but slower.'),
    ('The teacher does not speak in Urdu (or another language)',
        'Windows has no Urdu voice. Install the small free offline voice eSpeak NG (github.com/espeak-ng/espeak-ng/releases, about 10 MB, one time) and AIRA speaks Urdu, Hindi, Arabic, Chinese and more with it. Nothing goes online. If the AI writes in English letters (English or Roman Urdu) the normal English voice reads it. The text is always shown on the board and in the subtitle bar.'),
    ('I did not understand a step',
        'Under every step on the board press "Explain again (easier)" (only that step) or "Again from here" (that step and the rest). Or say: explain step 3 again. The easier explanation is added below with a green number. "Again from start" repeats the whole lesson at once.'),
    ('How do I stop the teacher or the assignment?',
        'Press the red Stop button in the Study tab. It stops the voice, the writing and the AI at once. Asking a new question also replaces the old lesson.'),
    ('Live typing did not start',
        'Turn on "Type it live in Word / WPS" in Study > Assignment (it also works when you attach files with the paperclip). AIRA brings Word or WPS to the front by itself. If it still cannot, you get the finished document instead. Do not click other windows while it types.'),
    ('The teacher or assignment is slow',
        'The AI runs on your laptop processor, so a long answer can take a few minutes. A 3B model is fast, a 7B model is better. Close heavy programs (see the Metrics tab). The teacher starts speaking as soon as the first step is ready.'),
    ('A command was not understood',
        'Say "help", or look at the examples above. Use short clear sentences, for example: open notepad, volume up, message <name> saying hello.'),
  ];

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      title: 'Help desk',
      icon: Icons.support_agent,
      padding: const EdgeInsets.fromLTRB(14, 14, 14, 6),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: Column(
          children: [
            for (final item in _items)
              ExpansionTile(
                tilePadding: EdgeInsets.zero,
                childrenPadding: const EdgeInsets.only(bottom: 10),
                iconColor: AppColors.cyan,
                collapsedIconColor: AppColors.textDim,
                title: Text(item.$1, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w600)),
                expandedAlignment: Alignment.centerLeft,
                expandedCrossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(item.$2, style: const TextStyle(fontSize: 12.5, color: AppColors.textDim, height: 1.4)),
                ],
              ),
          ],
        ),
      ),
    );
  }
}

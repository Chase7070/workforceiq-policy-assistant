'use strict';
// All model, policy and user text is inserted as text, never as HTML.
const $ = id => document.getElementById(id);
const state = {conversation: null, role: '', examples: [], waiting: false, started: 0, opener: null};

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, className, action) {
  const node = el('button', text, className);
  node.type = 'button';
  node.addEventListener('click', action);
  return node;
}

async function api(path, data) {
  let response;
  try {
    response = await fetch(path, data && {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)});
  } catch {
    throw new Error('The demo server is not running. Start it again, then try again.');
  }
  const result = await response.json();
  if (!response.ok) throw Object.assign(new Error(result.message), {code: result.error});
  return result;
}

function setWaiting(on) {
  state.waiting = on;
  for (const node of document.querySelectorAll('.examples button, #role, #brand, #fresh, #another, #send, .follow button, #chat-role, #chat-send, #chat-new, .problem button')) node.disabled = on;
}

function add(node, place = $('talk')) {
  place.append(node);
  node.scrollIntoView({block: 'nearest'});
}

function showProblem(message, action, label = 'Try again', place = $('talk')) {
  const box = el('div', undefined, 'problem');
  box.setAttribute('role', 'alert');
  box.append(el('p', message));
  if (action) box.append(button(label, 'secondary', () => { box.remove(); action(); }));
  add(box, place);
}

function showHome(home) {
  document.body.classList.toggle('home', home);
  $('ask-label').textContent = home ? 'What do you need to know?' : 'Ask a follow-up';
  $('question').placeholder = home ? 'Type your question in English' : '';
  if (home) $('talk').replaceChildren();
}

function showExamples(role) {
  const mine = state.examples.filter(example => example.role === role);
  $('examples-title').textContent = 'Common questions for ' + role;
  $('examples-note').hidden = !mine.length;
  $('examples').replaceChildren(...mine.map(example => {
    const item = el('li');
    item.append(button(example.turns[0], 'link', () => runExample(example)));
    const more = example.turns.length - 1;
    if (more) item.append(el('span', `Then ${more} follow-up question${more > 1 ? 's' : ''}`));
    return item;
  }));
  if (!mine.length) $('examples').append(el('li', 'No prepared questions for this job yet. Type your own above.'));
}

// Unsent text is cleared too. Only a question that could not be sent is put back.
async function begin(role, question = '') {
  $('question').value = question;
  closeSource();
  if (role !== state.role) showExamples(role);
  state.role = role;
  state.conversation = null;
  $('role').value = role;
  showHome(true);
  state.conversation = (await api('/api/open', {role})).conversation;
}

async function fresh(role, question) {
  if (state.waiting) return;
  try {
    await begin(role, question);
    $('question').focus();
  } catch (error) {
    showProblem(error.message, () => fresh(role, question));
  }
}

async function runExample(example) {
  if (state.waiting) return;
  try {
    await begin(example.role);
  } catch (error) {
    showProblem(error.message, () => runExample(example));
    return;
  }
  ask(example.turns[0]);
}

function pending(text = 'Checking the policies') {
  const node = el('p', '', 'pending');
  const started = Date.now();
  const update = () => {
    const seconds = Math.floor((Date.now() - started) / 1000);
    node.textContent = `${text}. ${seconds} s` + (seconds >= 12 ? '. The first answer can take longer while the model loads.' : '');
  };
  update();
  const timer = setInterval(update, 1000);
  return {node, stop() { clearInterval(timer); node.remove(); }};
}

async function ask(question) {
  if (state.waiting) return;
  showHome(false);
  for (const old of $('talk').querySelectorAll('.follow')) old.remove();
  const asked = el('h2', question, 'asked');
  add(asked);
  setWaiting(true);
  const wait = pending();
  add(wait.node);
  try {
    if (!state.conversation) state.conversation = (await api('/api/open', {role: state.role})).conversation;
    const result = await api('/api/ask', {conversation: state.conversation, question});
    wait.stop();
    add(answerCard(result, state.conversation, ask));
    // Start reading at the question, not at the end. The first one fits below the page header.
    if (asked === $('talk').firstElementChild) scrollTo(0, 0);
    else asked.scrollIntoView({block: 'start'});
  } catch (error) {
    wait.stop();
    // A full or expired conversation cannot continue. The question goes back into the box and is not
    // sent, because a follow-up may need rewording without the earlier answers.
    if (['limit', 'expired'].includes(error.code)) {
      showProblem(error.message, () => fresh(state.role, question), 'Start a new conversation');
    } else {
      showProblem(error.message, () => { asked.remove(); ask(question); });
    }
  } finally {
    setWaiting(false);
  }
}

// The page and the chat window each pass their own conversation and way to ask the next question.
function answerCard(result, conversation, next) {
  const card = el('article');
  if (result.status !== 'Answered') card.append(el('p', result.status, 'status'));
  card.append(el('p', result.conclusion, 'conclusion'));
  if (result.next_step) card.append(el('h3', 'What to do next'), el('p', result.next_step));
  card.append(el('h3', 'Read the policy'));
  if (result.sources.length) {
    const list = el('ul', undefined, 'sources');
    for (const source of result.sources) {
      const item = el('li');
      const open = button(source.title.replace(/^\S+ /, ''), 'link', event => openSource(source.ref, event.currentTarget, conversation));
      item.append(open, el('span', source.ref));
      list.append(item);
    }
    card.append(list);
  } else {
    card.append(el('p', 'No verified policy section supports this answer.', 'warn'));
  }
  if (result.unverified.length) {
    card.append(el('p', 'Not verified, the program could not match: ' + result.unverified.join('; '), 'warn'));
  }
  card.append(el('p', `Answered in ${result.seconds} s.`, 'meta'));
  if (result.following) {
    const follow = el('p', 'Next in this example: ', 'follow');
    follow.append(button(result.following, 'link', () => next(result.following)));
    card.append(follow);
  }
  return card;
}

// ---------- policy text ----------

function inline(node, text) {
  text.split(/\*\*(.+?)\*\*/).forEach((part, i) => {
    if (part) node.append(i % 2 ? el('strong', part) : part);
  });
  return node;
}

function table(lines) {
  const rows = lines.map(line => line.trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim()));
  const node = el('table');
  rows.filter((_, i) => i !== 1).forEach((cells, i) => {
    const row = el('tr');
    for (const cell of cells) row.append(inline(el(i ? 'td' : 'th'), cell));
    node.append(row);
  });
  const box = el('div', undefined, 'table');
  box.append(node);
  return box;
}

function policyText(text) {
  return text.trim().split(/\n\s*\n/).map(block => {
    const lines = block.split('\n');
    if (lines.length > 1 && lines.every(line => line.trim().startsWith('|'))) return table(lines);
    if (lines.every(line => line.startsWith('- '))) {
      const list = el('ul');
      for (const line of lines) list.append(inline(el('li'), line.slice(2)));
      return list;
    }
    return inline(el('p'), lines.join(' '));
  });
}

async function openSource(ref, opener, conversation) {
  try {
    const section = await api('/api/section', {conversation, ref});
    const [title, ...body] = section.text.split('\n');
    $('source-ref').textContent = `${section.document}, ${section.ref}`;
    $('source-title').textContent = title;
    $('source-text').replaceChildren(...policyText(body.join('\n')));
    $('source').hidden = false;
    document.body.classList.add('reading');
    state.opener = opener;
    $('source-title').focus();
  } catch (error) {
    showProblem(error.message, null, '', opener.closest('.chat-log') ?? $('talk'));
  }
}

function closeSource() {
  if ($('source').hidden) return;
  $('source').hidden = true;
  document.body.classList.remove('reading');
  if (state.opener?.isConnected) state.opener.focus();
}

// ---------- picture ----------

// A street of weatherboard houses: [x, width, wall height, roof height, wall, roof].
const HOUSES = [[20, 150, 70, 46, '#fff', '#1b1b1b'], [190, 120, 92, 0, '#e4572e', '#1b1b1b'], [330, 170, 64, 58, '#fff', '#2d5d7b'],
  [520, 130, 80, 44, '#f7efe2', '#1b1b1b'], [670, 160, 66, 50, '#2d5d7b', '#1b1b1b'], [850, 120, 96, 0, '#fff', '#e4572e'],
  [990, 170, 70, 56, '#f7efe2', '#2d5d7b'], [1180, 110, 84, 42, '#fff', '#1b1b1b'], [1310, 125, 68, 48, '#e4572e', '#1b1b1b']];

function drawStreet() {
  const add = (name, attributes) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', name);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    $('street').append(node);
  };
  for (const [x, w, h, r, wall, roof] of HOUSES) {
    const y = 162 - h;
    if (r) {
      add('rect', {x: x + w * .72, y: y - r * .95, width: 13, height: r, fill: '#1b1b1b'});
      add('path', {d: `M${x - 10} ${y}L${x + w / 2} ${y - r}L${x + w + 10} ${y}Z`, fill: roof});
    } else {
      add('rect', {x: x - 6, y: y - 10, width: w + 12, height: 12, fill: roof});
    }
    add('rect', {x, y, width: w, height: h, fill: wall});
    for (let line = y + 11; line < 160; line += 11) add('path', {d: `M${x} ${line}h${w}`, stroke: '#0002'});
    const glass = wall === '#2d5d7b' ? '#ffd23f' : '#2d3b45';
    add('rect', {x: x + w * .14, y: y + 18, width: w * .24, height: 26, fill: glass, stroke: '#fff', 'stroke-width': 3});
    add('rect', {x: x + w * .62, y: 162 - 46, width: w * .2, height: 46, fill: '#1b1b1b'});
  }
  add('rect', {x: 0, y: 162, width: 1440, height: 8, fill: '#1b1b1b'});
}

// ---------- chat window ----------

// Small talk and business keep separate messages. Nothing is saved, so a reload clears both.
const chat = {mode: '', texts: [], conversation: null};
const MODES = {
  talk: {placeholder: 'Say something, English or 中文', restart: 'Clear this chat', wait: 'Thinking'},
  business: {placeholder: 'Ask about a policy in English', restart: 'New question', wait: 'Checking the policies'},
};

function openChat() {
  if (!$('log-business').hasChildNodes()) $('chat-role').value = state.role;
  $('chat').hidden = false;
  $('chat-open').hidden = true;
  (chat.mode ? $('chat-text') : $('chat').querySelector('[data-mode]')).focus();
}

function closeChat() {
  $('chat').hidden = true;
  $('chat-open').hidden = false;
  $('chat-open').focus();
}

function pickMode(mode) {
  if (mode !== chat.mode) $('chat-text').value = '';      // Unsent text must not reach the other chat.
  chat.mode = mode;
  for (const node of $('chat').querySelectorAll('[data-mode]')) node.setAttribute('aria-pressed', node.dataset.mode === mode);
  for (const node of $('chat').querySelectorAll('[data-for]')) node.hidden = node.dataset.for !== mode;
  for (const name of Object.keys(MODES)) $('log-' + name).hidden = name !== mode;
  $('chat-choose').hidden = true;
  $('chat-form').hidden = false;
  $('chat-text').placeholder = MODES[mode].placeholder;
  $('chat-new').textContent = MODES[mode].restart;
  $('chat-text').focus();
}

function restartChat(mode, text = '') {
  if (mode === 'talk') chat.texts = [];
  else chat.conversation = null;
  $('log-' + mode).replaceChildren();
  $('chat-text').value = text;
  $('chat-text').focus();
}

async function reply(mode, text) {
  if (mode === 'talk') {
    const texts = [...chat.texts, text].slice(-9);      // The server accepts nine messages at most.
    const result = await api('/api/chat', {texts});
    chat.texts = [...texts, result.reply];
    return el('p', result.reply, 'theirs');
  }
  chat.conversation ??= (await api('/api/open', {role: $('chat-role').value})).conversation;
  const result = await api('/api/ask', {conversation: chat.conversation, question: text});
  return answerCard(result, chat.conversation, question => sendChat('business', question));
}

async function sendChat(mode, text) {
  if (state.waiting) return;
  const log = $('log-' + mode);
  for (const old of log.querySelectorAll('.follow')) old.remove();
  const mine = el('p', text, 'mine');
  add(mine, log);
  setWaiting(true);
  const wait = pending(MODES[mode].wait);
  add(wait.node, log);
  try {
    const answer = await reply(mode, text);
    wait.stop();
    add(answer, log);
    mine.scrollIntoView({block: 'start'});
  } catch (error) {
    wait.stop();
    if (['limit', 'expired'].includes(error.code)) {
      showProblem(error.message, () => restartChat(mode, text), 'Start a new conversation', log);
    } else {
      showProblem(error.message, () => { mine.remove(); sendChat(mode, text); }, 'Try again', log);
    }
  } finally {
    setWaiting(false);
  }
}

// ---------- start ----------

// Enter sends and Shift+Enter starts a new line. Enter that picks Chinese characters must not send:
// Safari reports it with key code 229 after the composition has ended.
function sendOnEnter(box, form) {
  box.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
}

$('form').addEventListener('submit', event => {
  event.preventDefault();
  const question = $('question').value.trim();
  if (!question || state.waiting) return;
  $('question').value = '';
  ask(question);
});
sendOnEnter($('question'), $('form'));
$('chat-form').addEventListener('submit', event => {
  event.preventDefault();
  const text = $('chat-text').value.trim();
  if (!text || state.waiting) return;
  $('chat-text').value = '';
  sendChat(chat.mode, text);
});
sendOnEnter($('chat-text'), $('chat-form'));
$('chat-open').addEventListener('click', openChat);
$('chat-close').addEventListener('click', closeChat);
$('chat-new').addEventListener('click', () => restartChat(chat.mode));
$('chat-role').addEventListener('change', () => restartChat('business'));
for (const node of $('chat').querySelectorAll('[data-mode]')) node.addEventListener('click', () => pickMode(node.dataset.mode));
$('role').addEventListener('change', () => fresh($('role').value));
for (const id of ['brand', 'fresh', 'another']) $(id).addEventListener('click', () => fresh(state.role));
$('close').addEventListener('click', closeSource);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || event.isComposing) return;
  if (!$('source').hidden) closeSource();
  else if (!$('chat').hidden) closeChat();
});

drawStreet();
(async () => {
  try {
    const setup = await api('/api/setup');
    for (const id of ['role', 'chat-role']) for (const role of setup.roles) $(id).append(new Option(role, role));
    state.examples = setup.examples;
    $('question').maxLength = $('chat-text').maxLength = setup.max_question;
    $('about').textContent = `Model: ${setup.model}, running on this computer. Policies in force on ${setup.date}.`;
    await begin('Claims Officer');
    if (setup.model_state === 'offline') showProblem('The local model is not running. Restart the demo, then try again.');
    if (setup.model_state === 'missing') showProblem('The local model file was not found in Ollama.');
  } catch (error) {
    showProblem(error.message);
  }
})();

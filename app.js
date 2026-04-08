/**
 * 채팅 주제 브랜치 관리 앱
 *
 * 구조:
 * - branches: Map<branchId, { id, name, parentId, originMessageId, messages[] }>
 * - 현재 브랜치에서 메시지를 선택 후 "⎇ 브랜치" 버튼으로 새 주제 분기
 * - 사이드바에서 브랜치 전환
 */

// ── 상태 ──────────────────────────────────────────────
let branches = new Map();
let currentBranchId = 'main';
let selectedMessageId = null;
let nextBranchNum = 1;

// ── 초기화 ────────────────────────────────────────────
function init() {
  branches.set('main', {
    id: 'main',
    name: 'main',
    description: '메인 대화',
    parentId: null,
    originMessageId: null,
    messages: [],
  });

  // 샘플 메시지 추가
  addMessage('main', 'assistant', '안녕하세요! 무엇을 도와드릴까요?');
  addMessage('main', 'user', '새 프로젝트를 시작하려고 해요. 결제 기능이랑 UI도 만들어야 하는데요.');
  addMessage('main', 'assistant', '좋아요! 결제 기능과 UI 디자인 모두 도와드릴 수 있어요. 어디서부터 시작할까요?');

  renderBranchList();
  renderMessages();
  updateHeader();
}

// ── 메시지 추가 ────────────────────────────────────────
function addMessage(branchId, role, text) {
  const branch = branches.get(branchId);
  if (!branch) return;
  const id = `msg-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
  branch.messages.push({ id, role, text, timestamp: new Date() });
  return id;
}

// ── 렌더: 브랜치 리스트 ────────────────────────────────
function renderBranchList() {
  const list = document.getElementById('branchList');
  list.innerHTML = '';

  branches.forEach((branch) => {
    const li = document.createElement('li');
    li.className = 'branch-item' + (branch.id === currentBranchId ? ' active' : '');
    li.dataset.branchId = branch.id;

    const depth = getBranchDepth(branch.id);
    li.style.paddingLeft = `${16 + depth * 12}px`;

    li.innerHTML = `
      <span class="branch-dot"></span>
      <span class="branch-name" title="${branch.name}">${branch.name}</span>
      <span class="branch-count">${branch.messages.length}</span>
    `;

    li.addEventListener('click', () => switchBranch(branch.id));
    list.appendChild(li);
  });
}

function getBranchDepth(branchId) {
  let depth = 0;
  let b = branches.get(branchId);
  while (b && b.parentId) {
    depth++;
    b = branches.get(b.parentId);
  }
  return depth;
}

// ── 렌더: 메시지 ──────────────────────────────────────
function renderMessages() {
  const container = document.getElementById('messages');
  const branch = branches.get(currentBranchId);
  container.innerHTML = '';

  if (!branch || branch.messages.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <span class="big-icon">💬</span>
        <span>아직 메시지가 없어요.</span>
      </div>`;
    return;
  }

  // 부모 브랜치 메시지 (origin까지) 표시
  const ancestorMessages = getAncestorMessages(branch);
  ancestorMessages.forEach((msg) => renderMessageEl(container, msg, true));

  // 현재 브랜치 메시지 표시
  branch.messages.forEach((msg) => renderMessageEl(container, msg, false));

  container.scrollTop = container.scrollHeight;
}

function getAncestorMessages(branch) {
  if (!branch.parentId || !branch.originMessageId) return [];

  const parent = branches.get(branch.parentId);
  if (!parent) return [];

  const parentAncestors = getAncestorMessages(parent);
  const originIndex = parent.messages.findIndex((m) => m.id === branch.originMessageId);
  const parentSlice = parent.messages.slice(0, originIndex + 1);

  return [...parentAncestors, ...parentSlice];
}

function renderMessageEl(container, msg, isAncestor) {
  const wrapper = document.createElement('div');
  wrapper.className = `message ${msg.role}`;

  const time = msg.timestamp.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' });
  const label = msg.role === 'user' ? '나' : 'AI';

  // 이 메시지를 origin으로 하는 브랜치 찾기
  const childBranches = [...branches.values()].filter(
    (b) => b.originMessageId === msg.id
  );

  let tagsHtml = '';
  if (childBranches.length > 0) {
    tagsHtml = childBranches
      .map(
        (b) =>
          `<span class="branch-tag" data-branch="${b.id}">⎇ ${b.name}</span>`
      )
      .join('');
  }

  let markerHtml = '';
  if (isAncestor) {
    const currentBranch = branches.get(currentBranchId);
    if (currentBranch && msg.id === currentBranch.originMessageId) {
      markerHtml = `<span class="branch-origin-marker">⎇ 여기서 "${currentBranch.name}" 브랜치 분기</span>`;
    }
  }

  wrapper.innerHTML = `
    <div class="message-meta">
      <span>${label}</span>
      <span>${time}</span>
    </div>
    <div class="message-bubble${selectedMessageId === msg.id ? ' selected' : ''}"
         data-msg-id="${msg.id}">
      ${escapeHtml(msg.text)}
    </div>
    ${tagsHtml}
    ${markerHtml}
  `;

  // 버블 클릭: 선택/해제
  if (!isAncestor) {
    wrapper.querySelector('.message-bubble').addEventListener('click', () => {
      toggleSelectMessage(msg.id);
    });
  }

  // 브랜치 태그 클릭: 해당 브랜치로 이동
  wrapper.querySelectorAll('.branch-tag').forEach((tag) => {
    tag.style.cursor = 'pointer';
    tag.addEventListener('click', (e) => {
      e.stopPropagation();
      switchBranch(tag.dataset.branch);
    });
  });

  container.appendChild(wrapper);
}

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// ── 메시지 선택 ────────────────────────────────────────
function toggleSelectMessage(msgId) {
  selectedMessageId = selectedMessageId === msgId ? null : msgId;
  renderMessages();
}

// ── 브랜치 전환 ────────────────────────────────────────
function switchBranch(branchId) {
  if (!branches.has(branchId)) return;
  currentBranchId = branchId;
  selectedMessageId = null;
  renderBranchList();
  renderMessages();
  updateHeader();
}

// ── 헤더 업데이트 ──────────────────────────────────────
function updateHeader() {
  const branch = branches.get(currentBranchId);
  document.getElementById('currentBranchBadge').textContent = `⎇ ${branch.name}`;
  document.getElementById('currentBranchDesc').textContent = branch.description || branch.name;
}

// ── 메시지 전송 ────────────────────────────────────────
function sendMessage() {
  const input = document.getElementById('messageInput');
  const text = input.value.trim();
  if (!text) return;

  addMessage(currentBranchId, 'user', text);
  input.value = '';

  renderBranchList();
  renderMessages();

  // 간단한 AI 응답 시뮬레이션
  setTimeout(() => {
    const reply = generateReply(text);
    addMessage(currentBranchId, 'assistant', reply);
    renderBranchList();
    renderMessages();
  }, 600);
}

function generateReply(text) {
  const replies = [
    `"${text}"에 대해 더 자세히 알려주세요!`,
    `좋은 아이디어네요! 구체적으로 어떻게 진행할지 이야기해봐요.`,
    `네, 이해했어요. 다음 단계는 어떻게 할까요?`,
    `흥미롭네요! 그 부분은 이렇게 접근해볼 수 있을 것 같아요.`,
    `그렇군요. 추가로 고려해야 할 부분이 있을까요?`,
  ];
  return replies[Math.floor(Math.random() * replies.length)];
}

// ── 브랜치 생성 ────────────────────────────────────────
function openBranchModal() {
  if (!selectedMessageId) {
    alert('먼저 메시지를 클릭하여 선택해주세요.\n선택한 메시지부터 새 브랜치가 시작됩니다.');
    return;
  }
  document.getElementById('modalOverlay').classList.add('open');
  document.getElementById('branchNameInput').value = '';
  setTimeout(() => document.getElementById('branchNameInput').focus(), 50);
}

function closeBranchModal() {
  document.getElementById('modalOverlay').classList.remove('open');
}

function createBranch() {
  const nameInput = document.getElementById('branchNameInput');
  const name = nameInput.value.trim();
  if (!name) {
    nameInput.focus();
    return;
  }
  if (!selectedMessageId) return;

  const branchId = `branch-${nextBranchNum++}`;
  const parentBranch = branches.get(currentBranchId);

  // 선택된 메시지까지의 인덱스
  const msgIndex = parentBranch.messages.findIndex((m) => m.id === selectedMessageId);

  branches.set(branchId, {
    id: branchId,
    name,
    description: `"${name}" 주제 브랜치`,
    parentId: currentBranchId,
    originMessageId: selectedMessageId,
    messages: [],
  });

  closeBranchModal();
  selectedMessageId = null;

  // 새 브랜치로 이동
  switchBranch(branchId);

  // 환영 메시지
  addMessage(branchId, 'assistant', `"${name}" 주제 브랜치가 생성되었어요! 이 주제에 대해 이야기해봐요.`);
  renderBranchList();
  renderMessages();
}

// ── 이벤트 바인딩 ──────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  init();

  document.getElementById('sendBtn').addEventListener('click', sendMessage);
  document.getElementById('messageInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  document.getElementById('branchBtn').addEventListener('click', openBranchModal);
  document.getElementById('cancelBranch').addEventListener('click', closeBranchModal);
  document.getElementById('confirmBranch').addEventListener('click', createBranch);
  document.getElementById('branchNameInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') createBranch();
    if (e.key === 'Escape') closeBranchModal();
  });

  document.getElementById('modalOverlay').addEventListener('click', (e) => {
    if (e.target === e.currentTarget) closeBranchModal();
  });
});

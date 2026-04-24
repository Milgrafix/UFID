const API_URL = 'http://localhost:8000/api';
let authToken = localStorage.getItem('ufip_token') || null;
let currentUser = null;
let currentWallets = [];

// DOM Elements
const authView = document.getElementById('auth-view');
const dashboardView = document.getElementById('dashboard-view');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const transferModal = document.getElementById('transfer-modal');
const historySection = document.getElementById('history-section');

// Initialize App
function initApp() {
    if (authToken) {
        fetchUserData();
    } else {
        showView('auth-view');
    }
}

function showView(viewId) {
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    document.getElementById(viewId).classList.add('active');
}

function switchAuthTab(tab) {
    document.getElementById('tab-login').classList.remove('active');
    document.getElementById('tab-register').classList.remove('active');
    document.getElementById(`tab-${tab}`).classList.add('active');
    
    if (tab === 'login') {
        loginForm.style.display = 'block';
        registerForm.style.display = 'none';
    } else {
        loginForm.style.display = 'none';
        registerForm.style.display = 'block';
    }
}

// Authentication
loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const phone = document.getElementById('login-phone').value;
    const password = document.getElementById('login-password').value;
    const errorDiv = document.getElementById('login-error');
    
    try {
        const res = await fetch(`${API_URL}/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ phone, password })
        });
        const data = await res.json();
        
        if (res.ok) {
            authToken = data.token;
            localStorage.setItem('ufip_token', authToken);
            errorDiv.textContent = '';
            fetchUserData();
        } else {
            errorDiv.textContent = data.error || 'Login failed';
        }
    } catch (err) {
        errorDiv.textContent = 'Network error. Please try again.';
    }
});

registerForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = document.getElementById('reg-name').value;
    const phone = document.getElementById('reg-phone').value;
    const password = document.getElementById('reg-password').value;
    const errorDiv = document.getElementById('reg-error');
    
    try {
        const res = await fetch(`${API_URL}/register`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, phone, password })
        });
        const data = await res.json();
        
        if (res.ok) {
            alert('Registration successful! Please login.');
            switchAuthTab('login');
            document.getElementById('login-phone').value = phone;
        } else {
            errorDiv.textContent = data.error || 'Registration failed';
        }
    } catch (err) {
        errorDiv.textContent = 'Network error. Please try again.';
    }
});

function logout() {
    authToken = null;
    currentUser = null;
    localStorage.removeItem('ufip_token');
    showView('auth-view');
}

// Fetch Data
async function fetchUserData() {
    try {
        const res = await fetch(`${API_URL}/me`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        
        if (res.ok) {
            const data = await res.json();
            currentUser = data.user;
            document.getElementById('user-greeting').textContent = `Welcome, ${currentUser.name}`;
            fetchWallets();
            showView('dashboard-view');
        } else {
            logout();
        }
    } catch (err) {
        console.error('Error fetching user data', err);
    }
}

async function fetchWallets() {
    try {
        const res = await fetch(`${API_URL}/wallets`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const data = await res.json();
        
        if (res.ok) {
            currentWallets = data.wallets;
            renderWallets();
        }
    } catch (err) {
        console.error('Error fetching wallets', err);
    }
}

function renderWallets() {
    const container = document.getElementById('wallets-container');
    container.innerHTML = '';
    
    let totalBalance = 0;
    
    // Update Transfer Select
    const transferFromSelect = document.getElementById('transfer-from');
    transferFromSelect.innerHTML = '';
    
    currentWallets.forEach(wallet => {
        totalBalance += wallet.balance;
        
        // Add to dashboard
        const card = document.createElement('div');
        card.className = `wallet-card ${wallet.network.toLowerCase()}`;
        card.innerHTML = `
            <div class="wallet-info">
                <h4>${wallet.network}</h4>
                <p>ID: ${wallet.id.substring(0, 8)}...</p>
            </div>
            <div class="wallet-balance">ZiG ${wallet.balance.toFixed(2)}</div>
        `;
        container.appendChild(card);
        
        // Add to transfer modal
        const option = document.createElement('option');
        option.value = wallet.network;
        option.textContent = `${wallet.network} (ZiG ${wallet.balance.toFixed(2)})`;
        transferFromSelect.appendChild(option);
    });
    
    document.getElementById('total-balance').textContent = `ZiG ${totalBalance.toFixed(2)}`;
}

// Transfer Flow
function showTransferModal() {
    transferModal.classList.add('active');
    document.getElementById('transfer-msg').textContent = '';
    document.getElementById('transfer-msg').className = '';
}

function hideTransferModal() {
    transferModal.classList.remove('active');
}

document.getElementById('transfer-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const from_network = document.getElementById('transfer-from').value;
    const to_network = document.getElementById('transfer-to').value;
    const recipient_phone = document.getElementById('transfer-phone').value;
    const amount = document.getElementById('transfer-amount').value;
    
    const msgDiv = document.getElementById('transfer-msg');
    const submitBtn = document.getElementById('transfer-submit-btn');
    
    submitBtn.disabled = true;
    submitBtn.textContent = 'Processing...';
    
    try {
        const res = await fetch(`${API_URL}/transfer`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${authToken}`
            },
            body: JSON.stringify({ from_network, to_network, recipient_phone, amount })
        });
        const data = await res.json();
        
        if (res.ok) {
            msgDiv.textContent = 'Transfer Successful!';
            msgDiv.className = 'success';
            fetchWallets(); // refresh balances
            setTimeout(hideTransferModal, 2000);
            document.getElementById('transfer-form').reset();
        } else {
            msgDiv.textContent = data.error || 'Transfer failed';
            msgDiv.className = 'error';
        }
    } catch (err) {
        msgDiv.textContent = 'Network error';
        msgDiv.className = 'error';
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Send Money';
    }
});

// History Flow
async function fetchHistory() {
    historySection.style.display = 'block';
    const list = document.getElementById('transaction-list');
    list.innerHTML = '<li class="tx-item">Loading...</li>';
    
    try {
        const res = await fetch(`${API_URL}/history`, {
            headers: { 'Authorization': `Bearer ${authToken}` }
        });
        const data = await res.json();
        
        if (res.ok) {
            list.innerHTML = '';
            if (data.history.length === 0) {
                list.innerHTML = '<li class="tx-item">No transactions found.</li>';
                return;
            }
            
            data.history.forEach(tx => {
                const isIncoming = tx.recipient_phone === currentUser.phone;
                const sign = isIncoming ? '+' : '-';
                const amountClass = isIncoming ? 'positive' : 'negative';
                const desc = isIncoming ? `From ${tx.from_network}` : `To ${tx.recipient_phone} (${tx.to_network})`;
                const date = new Date(tx.timestamp * 1000).toLocaleString();
                
                const li = document.createElement('li');
                li.className = 'tx-item';
                li.innerHTML = `
                    <div class="tx-details">
                        <h4>${isIncoming ? 'Received' : 'Transfer'}</h4>
                        <p>${desc} • ${date}</p>
                    </div>
                    <div class="tx-amount ${amountClass}">${sign}ZiG ${tx.amount.toFixed(2)}</div>
                `;
                list.appendChild(li);
            });
        }
    } catch (err) {
        list.innerHTML = '<li class="tx-item">Failed to load history</li>';
    }
}

function hideHistory() {
    historySection.style.display = 'none';
}

// Start
initApp();

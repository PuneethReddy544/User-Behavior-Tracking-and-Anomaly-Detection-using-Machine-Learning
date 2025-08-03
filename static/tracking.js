let startTime = Date.now();
let timerInterval;
let scrollSpeedDisplay = document.getElementById("scroll-speed");
let typingSpeedDisplay = document.getElementById("typing-speed");
let timerDisplay = document.getElementById("timer");
let typingBox = document.getElementById("typing-box");
let startBotBtn = document.getElementById("start-bot");
let botTyping = false;

let metrics = {
    user_id: "user1",
    avg_mouse_x: 0,
    avg_mouse_y: 0,
    num_clicks: 0,
    scroll_speed: 0,
    typing_speed: 0
};

let mouseX = [];
let mouseY = [];
let keyPressTimes = [];
let lastScrollTop = window.scrollY;
let lastTimestamp = Date.now();

// Start countdown timer
function startTimer(duration) {
    let timeLeft = duration;
    timerInterval = setInterval(() => {
        timeLeft--;
        timerDisplay.textContent = `Time Remaining: ${timeLeft}s`;
        if (timeLeft <= 0) {
            clearInterval(timerInterval);
            sendMetrics();
        }
    }, 1000);
}

// Track mouse movements
document.addEventListener("mousemove", (e) => {
    mouseX.push(e.clientX);
    mouseY.push(e.clientY);
});

// Track clicks
document.addEventListener("click", () => {
    metrics.num_clicks++;
});

// Track typing speed
if (typingBox) {
    typingBox.addEventListener("keydown", () => {
        const now = Date.now();
        if (keyPressTimes.length > 0) {
            const diff = now - keyPressTimes[keyPressTimes.length - 1];
            metrics.typing_speed = diff;
            typingSpeedDisplay.textContent = `Typing Speed: ${diff} ms/keystroke`;
        }
        keyPressTimes.push(now);
    });

    // Bot auto-typing
    if (startBotBtn) {
        startBotBtn.addEventListener("click", () => {
            if (botTyping) return; // Prevent multiple bots
            botTyping = true;
            typingBox.value = "";
            keyPressTimes.length = 0;

            // Function to generate a random letter
            function getRandomChar() {
                const chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
                return chars.charAt(Math.floor(Math.random() * chars.length));
            }

            let botInterval;
            let botStart = Date.now();

            function stopBotAndDetect() {
                botTyping = false;
                clearInterval(botInterval);
                // Immediately trigger detection and logout
                sendMetrics();
            }

            // Start bot typing random characters
            botInterval = setInterval(() => {
                if (!botTyping) return;
                const char = getRandomChar();
                const event = new KeyboardEvent('keydown', {key: char});
                typingBox.dispatchEvent(event);
                typingBox.value += char;
                // After 10 seconds, trigger detection and logout
                if (Date.now() - botStart >= 10000) {
                    stopBotAndDetect();
                }
            }, 5); // 5ms per char (very fast)
        });
    }
}

// Track scroll speed
window.addEventListener("scroll", () => {
    const currentScrollTop = window.scrollY;
    const currentTime = Date.now();

    const distance = Math.abs(currentScrollTop - lastScrollTop);
    const timeElapsed = (currentTime - lastTimestamp) / 1000;
    const scrollSpeed = timeElapsed > 0 ? (distance / timeElapsed).toFixed(2) : 0;

    metrics.scroll_speed =
        metrics.scroll_speed === 0
            ? parseFloat(scrollSpeed)
            : (metrics.scroll_speed + parseFloat(scrollSpeed)) / 2;

    scrollSpeedDisplay.textContent = `Scroll Speed: ${metrics.scroll_speed.toFixed(2)} px/s`;

    lastScrollTop = currentScrollTop;
    lastTimestamp = currentTime;
});

// Send user metrics to the server
function sendMetrics() {
    if (mouseX.length > 0 && mouseY.length > 0) {
        metrics.avg_mouse_x = mouseX.reduce((a, b) => a + b, 0) / mouseX.length;
        metrics.avg_mouse_y = mouseY.reduce((a, b) => a + b, 0) / mouseY.length;
    }

    fetch('/track', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(metrics)
    })
    .then(response => response.json())
    .then(result => {
        console.log("Metrics sent:", result);

        if (result.Prediction === 'bot' && result.Action === 'logout') {
            alert("Unauthorized behavior detected. Logging out...");
            setTimeout(() => {
                window.location.replace("/logout");
            }, 1000);
        } else {
            console.log("Prediction:", result.Prediction);
        }
    })
    .catch(error => {
        console.error('Error:', error);
    });
}

// Start the tracking and timer
startTimer(30);

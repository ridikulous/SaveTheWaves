document.addEventListener("DOMContentLoaded", function() {
  // Function to check if the current window is inside an iframe
  function inIframe() {
    try {
      return window.self !== window.top;
    } catch (e) {
      return true;
    }
  }

  // Check if user is logged in by looking for welcome card
  function checkUserLoggedIn() {
    console.log("Checking user login status...")
    
    // Look for welcome card with user data (this is the primary indicator)
    const welcomeCard = document.querySelector('.welcome-card[data-username]');
    const hasUserData = welcomeCard && welcomeCard.dataset.username;
    
    // Check for session cookie as backup
    const hasSessionCookie = document.cookie.includes('session=');
    
    console.log("Welcome card with user data:", hasUserData ? "found" : "none");
    console.log("Session cookie exists:", hasSessionCookie);
    
    // User is logged in if welcome card with user data exists
    const isLoggedIn = !!hasUserData;
    console.log("Login status:", isLoggedIn);
    
    return isLoggedIn;
  }

  // Get login status
  const isLoggedIn = checkUserLoggedIn();

  // Declare authLinks and userLinks at the proper scope after navbar is created
  let authLinks, userLinks;



// Function to validate user against database
function validateUserInDatabase() {
  console.log("Running user validation...");
  
  // Check if welcome card with user data exists
  const welcomeCard = document.querySelector('.welcome-card[data-username]');
  if (!welcomeCard || !welcomeCard.dataset.username) {
    console.log("VALIDATION CHECK - No welcome card with user data, skipping validation");
    return;
  }

  console.log("VALIDATION CHECK - Welcome card found, sending validation request to server");

  // Make an API call to check if user exists in DB (using session cookie)
  fetch('/validate-user', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({}),
    credentials: 'same-origin' // Include cookies with request
  })
  .then(response => {
    console.log("VALIDATION CHECK - Response status:", response.status);
    return response.json();
  })
  .then(data => {
    console.log("VALIDATION CHECK - Server response:", data);

    if (!data.valid) {
      console.log("VALIDATION CHECK - User not found in database, logging out");
      // Clear session cookies
      document.cookie.split(";").forEach(function(c) {
        document.cookie = c.replace(/^ +/, "").replace(/=.*/, "=;expires=" + new Date().toUTCString() + ";path=/");
      });
      // Redirect to home page
      window.location.href = '/';
    } else {
      console.log("VALIDATION CHECK - User validated successfully:", data);
    }
  })
  .catch(error => {
    console.error('VALIDATION CHECK - Error validating user:', error);
  });
}

// Run validation if user is logged in
if (isLoggedIn) {
  validateUserInDatabase();
}

// Check if on auth pages
const onAuthPage = window.location.pathname.includes('/login') || 
                  window.location.pathname.includes('/signup') || 
                  window.location.pathname.includes('/select-account');

    // Fix navigation buttons on login/signup pages
    const backButton = document.querySelector('.back-button');
    const homeButton = document.querySelector('.navbar-brand');
    if (backButton) {
      if (onAuthPage) {
        backButton.style.display = 'none';
      } else {
        backButton.style.width = 'auto';
        backButton.style.display = 'inline-block';
      }
    }
    if (homeButton && onAuthPage) {
      homeButton.style.marginLeft = '20px';
    }

    // Add top margin to auth page container
    const authPageContainer = document.querySelector('.container');
    if (authPageContainer && onAuthPage) {
      authPageContainer.style.marginTop = '30px';
    }
  

  // If in an iframe, hide the navbar
  if (inIframe()) {
    const navElement = document.querySelector('nav');
    if(navElement) {
      navElement.style.display = 'none';
    }
  }

  // Make sure error container is below navbar
  const errorContainer = document.querySelector('.error-container');
  const navBar = document.querySelector('nav');
  if (errorContainer && navBar) {
    const navHeight = navBar.offsetHeight;
    errorContainer.style.marginTop = (navHeight + 20) + 'px';
  }

  // Check if nav element exists before modifying it
  const navElement = document.querySelector("nav");
  if (navElement) {
    navElement.innerHTML = `
<style>
/* Reset styles for consistent navbar */
body {
  margin: 0;
  padding: 0;
  padding-top: 80px; /* Space for fixed navbar */
}

/* Preserve centering for event detail wrapper */
#event-detail-wrapper {
  width: 100% !important;
  display: flex !important;
  justify-content: center !important;
  margin-left: auto !important;
  margin-right: auto !important;
  position: relative !important;
  left: 0 !important;
  transform: none !important;
}

/* Ensure container inside event detail wrapper stays centered */
#event-detail-wrapper .container {
  max-width: 800px !important;
  width: 100% !important;
  margin: 0 auto !important;
  left: 0 !important;
  transform: none !important;
}

/* Main navbar styling */
nav {
  background: white;
  width: 100%;
  position: fixed;
  top: 0;
  left: 0;
  z-index: 1000;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  height: auto;
}

/* Back button */
.back-button {
  background: none;
  border: 2px solid #0a2d6d;
  color: #0a2d6d;
  font-size: 18px;
  cursor: pointer;
  padding: 8px 15px;
  display: flex;
  align-items: center;
  gap: 5px;
  position: absolute;
  right: 20px;
  z-index: 10;
  border-radius: 20px;
  transition: all 0.3s ease;
  overflow: hidden;
}

.back-button:hover {
  background-color: #0a2d6d;
  color: white;
  transform: translateY(-3px);
  box-shadow: 0 4px 8px rgba(10, 45, 109, 0.3);
}

.back-button:active {
  transform: translateY(0);
  box-shadow: 0 2px 4px rgba(10, 45, 109, 0.3);
}

/* Navigation container */
.article-nav {
  display: flex;
  justify-content: space-between;
  max-width: 90%;
  margin: 0 auto;
  font-family: 'Roboto', sans-serif;
  align-items: center;
  padding: 10px 20px;
  position: relative;
  height: 60px;
}

.article-nav a {
  color: #0a2d6d;
  transition: 0.3s all ease-in-out;
  display: flex;
  align-items: center;
  text-decoration: none;
}

.article-nav a:hover {
  opacity: 0.8;
  text-decoration: underline;
}

/* Menu items */
.menu-items {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 15px;
    margin-left: auto;
    max-width: 44%;
}

#auth-links, #user-links {
  display: flex;
  flex-direction: row;
  gap: 15px;
  align-items: center;
  justify-content: center;
}

.menu-items a {
  padding: 10px 0;
  font-size: 16px;
}

/* Logo styling */
.logo-container {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  align-items: center;
  z-index: 5;
}

.logo {
  display: flex;
  align-items: center;
  justify-content: center;
}

.logo img {
  border-radius: 12px;
  width: 50px;
  height: 50px;
  transition: transform 0.3s ease;
}

.logo:hover img {
  transform: scale(1.05);
}

/* Mobile navigation */
.nav-toggle {
  display: none;
}

.burger-menu {
  display: none;
  cursor: pointer;
}

.burger-menu img {
  width: 30px;
  height: 30px;
}

/* Responsive adjustments */
@media only screen and (max-width: 1420px) {
  .article-nav {
    padding: 10px;
    height: auto;
    flex-wrap: wrap;
  }

  .nav-toggle {
    display: none;
  }

  .burger-menu {
    display: block;
    margin-left: 10px;
    z-index: 11;
  }

  .menu-items {
    display: none;
    background: white;
    position: absolute;
    top: 100%;
    left: 0;
    width: 100%;
    flex-direction: column;
    padding: 10px 0;
    box-shadow: 0 5px 10px rgba(0,0,0,0.1);
    gap: 0;
  }

  /* Keep auth links and user links horizontal even in mobile view */
  .menu-items .auth-links, 
  .menu-items .user-links {
    display: flex;
    flex-direction: row;
    gap: 15px;
    justify-content: center;
    width: 200%;
  }

  .menu-items a {
    width: auto;
    padding: 15px 20px;
    border-bottom: 1px solid #f0f0f0;
    display: inline-block;
  }

  @media (max-width: 768px) {
    .menu-items a {
      width: 100%;
      display: block;
    }
  }

  .nav-toggle:checked ~ .menu-items {
    display: flex;
  }

  .logo-container {
    position: static;
    transform: none;
    margin: 0 auto;
  }

  .logo img {
    width: 40px;
    height: 40px;
  }
}
</style>

<div class="article-nav">
    <input type="checkbox" class="nav-toggle" id="nav-toggle">
    <label for="nav-toggle" class="burger-menu">
        <img src="/static/menu.svg" alt="Menu">
    </label>

    <div class="menu-items" style="padding-left: 0; margin-left: -10px;">
        <a href="/" style="width: auto; display: inline-block;">Home</a>
        <a href="/bio" style="width: auto; display: inline-block;">About</a>
        <a href="/donate" style="width: auto; display: inline-block;">Donate</a>
        
        <!-- Logged out links -->
        <a class="auth-links" href="/login" style="width: auto; display: inline-block;">Login</a>
        <a class="auth-links" href="/select-account" style="width: auto; display: inline-block;">Signup</a>

        <!-- Volunteer links -->
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/events">Events</a>
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/map">Conservation Centers</a>
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/calendar">Calendar</a>
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/wallet">My Wallet</a>
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/settings">Settings</a>
        <a class="volunteer-links user-links" style="display: none; width: auto;" href="/logout">Logout</a>

        <!-- Aquarium links -->
        <a class="aquarium-links user-links" style="display: none; width: auto;" href="/create-event">Create Event</a>
    </div>

    <div class="logo-container">
        <a href="/" class="logo">
            <img src="/static/logo.png" alt="Logo">
        </a>
    </div>

    <button onclick="history.back()" class="back-button" style="width: auto; display: inline-block; position: absolute; right: 10px; max-width: 100px; border-radius: 20px; border: 2px solid #0a2d6d; transition: all 0.3s ease; padding: 8px 15px;">← Back</button>
</div>`;
  }

  // Fix console errors by ensuring elements exist before accessing them
  if (document.getElementById('nav-toggle')) {
    const navToggle = document.getElementById('nav-toggle');
    const menuItems = document.querySelector('.menu-items');

    if (navToggle && menuItems) {
      navToggle.addEventListener('change', function() {
        if (this.checked) {
          menuItems.style.display = 'flex';
        } else {
          menuItems.style.display = '';
        }
      });
    }
  }

  // Now get the navbar links after they've been created
  authLinks = document.querySelectorAll('.auth-links');
  userLinks = document.querySelectorAll('.user-links');

  // Function to show appropriate navbar based on user type
  function showNavbarForUserType() {
    // Hide ALL user-specific links initially
    document.querySelectorAll('.menu-items a').forEach(link => {
      if (link.href && (link.href.includes('/events') || 
                       link.href.includes('/map') || 
                       link.href.includes('/calendar') || 
                       link.href.includes('/wallet') || 
                       link.href.includes('/settings') || 
                       link.href.includes('/logout') ||
                       link.href.includes('/create-event') ||
                       link.href.includes('/org-dashboard') ||
                       link.href.includes('/login') ||
                       link.href.includes('/select-account'))) {
        link.style.display = 'none';
      }
    });

    if (!isLoggedIn) {
      // Show ONLY login/signup links
      document.querySelectorAll('.auth-links').forEach(link => {
        link.style.display = 'inline-block';
      });
      console.log("Showing auth links (login/signup)");
      return;
    }

    // User is logged in - get user type from welcome card
    const welcomeCard = document.querySelector('.welcome-card[data-usertype]');
    let userType = '';
    
    if (welcomeCard && welcomeCard.dataset.usertype) {
      userType = welcomeCard.dataset.usertype;
    } else {
      // Default to volunteer if no user type specified
      userType = 'joiner';
    }

    console.log("Detected user type from welcome card:", userType);

    if (userType === 'aquarium') {
      // Show ONLY aquarium-specific links
      document.querySelectorAll('.menu-items a').forEach(link => {
        if (link.href && (link.href.includes('/create-event') || 
                         link.href.includes('/org-dashboard') || 
                         link.href.includes('/calendar') ||
                         link.href.includes('/settings') ||
                         link.href.includes('/logout'))) {
          link.style.display = 'inline-block';
        }
      });
      console.log("Showing aquarium navbar");
    } else {
      // Show ONLY volunteer links for 'joiner' or any other type
      document.querySelectorAll('.menu-items a').forEach(link => {
        if (link.href && (link.href.includes('/events') || 
                         link.href.includes('/map') || 
                         link.href.includes('/calendar') ||
                         link.href.includes('/wallet') ||
                         link.href.includes('/settings') ||
                         link.href.includes('/logout'))) {
          link.style.display = 'inline-block';
        }
      });
      console.log("Showing volunteer navbar");
    }
  }

  // Apply the correct navbar based on welcome card data
  showNavbarForUserType();

  // No need for event listener to clear localStorage since we're using cookies now
  // Cookie will be handled by the server when logout occurs
});

function setSVGContent(selector, content) {
  document.querySelectorAll(selector).forEach(svgElement => {
    svgElement.innerHTML = content;
  });
}

const likecontent = `<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" width="20" height="20">
  <path d="M1 21h4V9H1v12zM23 10c0-1.1-.9-2-2-2h-6.31l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L14.17 1 7.59 7.59C7.21 7.95 7 8.45 7 9v10c0 1.1.9 2 2 2h8c.78 0 1.48-.45 1.83-1.14l3.02-6.03c.09-.18.15-.38.15-.59v-2z"/>
</svg>`;

setSVGContent(".likesvg", likecontent);

const deletecontent = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" height="30px" width="30px" version="1.1" viewBox="0 0 315 315" enable-background="new 0 0 315 315">
        <g>
          <path d="m256.774,23.942h-64.836v-6.465c0-9.636-7.744-17.477-17.263-17.477h-34.348c-9.521,0-17.266,7.841-17.266,17.478v6.465h-64.835c-9.619,0-17.445,7.76-17.445,17.297v11.429c0,7.168 4.42,13.33 10.698,15.951 1.989,39.623 13.5,231.193 14.018,239.801 0.222,3.696 3.284,6.58 6.987,6.58h170.033c3.703,0 6.766-2.884 6.987-6.58 0.518-8.607 12.028-200.178 14.018-239.801 6.278-2.621 10.698-8.783 10.698-15.951v-11.43c5.68434e-14-9.537-7.826-17.297-17.446-17.297zm-119.713-6.464c0-1.918 1.465-3.478 3.266-3.478h34.348c1.8,0 3.264,1.56 3.264,3.478v6.465h-40.877v-6.465zm-82.282,23.761c0-1.818 1.546-3.297 3.445-3.297h198.549c1.899,0 3.445,1.478 3.445,3.297v11.429c0,1.819-1.546,3.299-3.445-3.299h-198.548c-1.899,0-3.445-1.479-3.445-3.299v-11.429zm181.143,259.761h-156.848c-2.055-34.247-11.479-191.674-13.51-231.033h183.867c-2.031,39.359-11.454,196.786-13.509,231.033z"/>
          <path d="m157.5,95.125c-3.866,0-7,3.134-7,7v176.109c0,3.866 3.134,7 7,7 3.866,0 7-3.134 7-7v-176.109c0-3.866-3.134-7-7-7z"/>
          <path d="m110.2,102.04c-0.202-3.86-3.507-6.837-7.355-6.625-3.86,0.201-6.827,3.494-6.625,7.355l9.182,175.829c0.195,3.736 3.285,6.635 6.984,6.635 0.123,0 0.247-0.003 0.371-0.01 3.86-0.201 6.827-3.494 6.625-7.355l-9.182-175.829z"/>
          <path d="m212.155,95.415c-3.899-0.223-7.153,2.764-7.355,6.625l-9.184,175.829c-0.202,3.861 2.765,7.154 6.625,7.355 0.125,0.007 0.248,0.01 0.371,0.01 3.698,0 6.789-2.898 6.984-6.635l9.184-175.829c0.202-3.861-2.764-7.154-6.625-7.355z"/>
        </g>
    </svg>`;

setSVGContent(".deletesvg", deletecontent);

const editcontent = `<svg  xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" fill="#000000" version="1.1" id="Capa_1" width="30px" height="30px" viewBox="0 0 494.936 494.936" xml:space="preserve">
  <g>
    <g>
      <path d="M389.844,182.85c-6.743,0-12.21,5.467-12.21,12.21v222.968c0,23.562-19.174,42.735-42.736,42.735H67.157    c-23.562,0-42.736-19.174-42.736-42.735V150.285c0-23.562,19.174-42.735,42.736-42.735h267.741c6.743,0,12.21-5.467,12.21-12.21    s-5.467-12.21-12.21-12.21H67.157C30.126,83.13,0,113.255,0,150.285v267.743c0,37.029,30.126,67.155,67.157,67.155h267.741    c37.03,0,67.156-30.126,67.156-67.155V195.061C402.054,188.318,396.587,182.85,389.844,182.85z"/>
      <path d="M483.876,20.791c-14.72-14.72-38.669-14.714-53.377,0L221.352,229.944c-0.28,0.28-3.434,3.559-4.251,5.396l-28.963,65.069    c-2.057,4.619-1.056,10.027,2.521,13.6c2.337,2.336,5.461,3.576,8.639,3.576c1.675,0,3.362-0.346,4.96-1.057l65.07-28.963    c1.83-0.815,5.114-3.97,5.396-4.25L483.876,74.169c7.131-7.131,11.06-16.61,11.06-26.692    C494.936,37.396,491.007,27.915,483.876,20.791z M466.61,56.897L257.457,266.05c-0.035,0.036-0.055,0.078-0.089,0.107    l-33.989,15.131L238.51,247.3c0.03-0.036,0.071-0.055,0.107-0.09L447.765,38.058c5.038-5.039,13.819-5.033,18.846,0.005    c2.518,2.51,3.905,5.855,3.905,9.414C470.516,51.036,469.127,54.38,466.61,56.897z"/>
    </g>
  </g>
  </svg>`;

setSVGContent(".editsvg", editcontent);

function ScrollEffect(elementId) {
  const element = document.getElementById(elementId);
  if (!element) {
    console.error(`Element with ID '${elementId}' not found.`);
    return;
  }

  // Inject CSS for the scroll effect
  const style = document.createElement('style');
  style.innerHTML = `
      .scroll-effect {
          opacity: 0;
          transform: translateY(50px);
          transition: transform 1s ease, opacity 1s ease;
      }

      .scroll-effect.show {
          opacity: 1;
          transform: translateY(0);
      }
  `;
  document.head.appendChild(style);

  // Add the scroll-effect class to the element
  element.classList.add('scroll-effect');

  // Add event listener for scroll
  window.addEventListener('scroll', function () {
    const elementPosition = element.getBoundingClientRect().top;
    const windowHeight = window.innerHeight;

    // Check if the element is within the viewport
    if (elementPosition < windowHeight - 200) {
      element.classList.add('show');
    } else {
      element.classList.remove('show');
    }
  });
}

document.addEventListener("DOMContentLoaded", function() {
  function inIframe() {
    console.log("running");
    try {
      return window.self !== window.top;
    } catch (e) {
      return true;
    }
  }

  if (inIframe()) {
    console.log("running");
    const footer = document.querySelector('footer');
    const navElement = document.querySelector('nav');
    if(navElement) {
      navElement.style.display = 'none';
    }
    if(footer) {
      footer.style.display = 'none';
    }
  }

  // Scroll button functionality has been moved to individual pages

  // Add footer content if footer exists
  const footer = document.querySelector("footer");
  if (footer) {
    footer.innerHTML = `<br><style>footer a{
      color:grey;
      text-decoration: underline;
    }footer {
      background-color: #262626;
      color: #fff;
      text-align: center;
      padding: 20px;
    }

    footer p {
      margin: 0;
      text-align: center
    }</style>
    <a href="/">Home</a>&nbsp;&nbsp;<a href="/about">About Us</a>&nbsp;&nbsp;<a href="/events">Events</a>&nbsp;<a href="/donate">Donate</a>&nbsp;<a href="/map">Conservation Centers</a>
    <br>
    <p style="font-size: 12px;">© 2025 Nikolas Rowland and Save the Waves™. All rights reserved. </p>`;
  }

  function toggleNotifications() {
    const dropdown = document.getElementById('notificationDropdown');
    if (dropdown) {
      dropdown.style.display = dropdown.style.display === 'block' ? 'none' : 'block';
    }
  }

  function updateNotificationCount() {
    const notifications = document.querySelectorAll('.notification-item');
    const count = notifications.length;
    const bell = document.querySelector('.bell-btn');
    if (bell) {
      if (count > 0) {
        bell.innerHTML = `🔔 <span style="background: red; color: white; border-radius: 50%; padding: 2px 6px; font-size: 12px; position: absolute; top: -5px; right: -5px;">${count}</span>`;
      } else {
        bell.innerHTML = '🔔';
      }
    }
  }
});

function togglePassword() {
  const passwordInput = document.getElementById('password');
  const eyeIcon = document.getElementById('eyeIcon');

  // Store current dimensions before changing type
  const currentWidth = passwordInput.offsetWidth;
  const currentHeight = passwordInput.offsetHeight;

  if (passwordInput.type === 'password') {
    passwordInput.type = 'text';
    eyeIcon.innerHTML = `
      <circle cx="12" cy="12" r="3"></circle>
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
    `;
  } else {
    passwordInput.type = 'password';
    eyeIcon.innerHTML = `
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
      <circle cx="12" cy="12" r="3"></circle>
    `;
  }

  // Force the input to maintain its dimensions
  passwordInput.style.width = currentWidth + 'px';
  passwordInput.style.height = currentHeight + 'px';

  // Reset to original styles after a short delay to ensure responsive behavior
  setTimeout(() => {
    passwordInput.style.width = '100%';
    passwordInput.style.height = '';
  }, 300);
}
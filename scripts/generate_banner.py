import xml.etree.ElementTree as ET

svg_content = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-label="Separ Banner">
  <title>Separ — Legal &amp; Contract Intelligence</title>
  <defs>
    <!-- Gradients -->
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0B1020"/>
      <stop offset="50%" stop-color="#0E152E"/>
      <stop offset="100%" stop-color="#060912"/>
    </linearGradient>

    <linearGradient id="brandLinear" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FF9A4D"/>
      <stop offset="33%" stop-color="#FF5C47"/>
      <stop offset="67%" stop-color="#8B5CF6"/>
      <stop offset="100%" stop-color="#38BDF8"/>
    </linearGradient>

    <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF9A4D" stop-opacity="0.5"/>
      <stop offset="35%" stop-color="#FF5C47" stop-opacity="0.2"/>
      <stop offset="70%" stop-color="#8B5CF6" stop-opacity="0.3"/>
      <stop offset="100%" stop-color="#38BDF8" stop-opacity="0.5"/>
    </linearGradient>

    <linearGradient id="cardGrad1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1E2749" stop-opacity="0.75"/>
      <stop offset="100%" stop-color="#0F172A" stop-opacity="0.85"/>
    </linearGradient>

    <linearGradient id="shieldGrad" x1="18" y1="50" x2="82" y2="50" gradientUnits="userSpaceOnUse">
      <stop offset="0.000" stop-color="#FF9A4D"/>
      <stop offset="0.333" stop-color="#FF5C47"/>
      <stop offset="0.667" stop-color="#8B5CF6"/>
      <stop offset="1.000" stop-color="#38BDF8"/>
    </linearGradient>

    <!-- Radial Ambient Glows -->
    <radialGradient id="leftGlow" cx="20%" cy="40%" r="50%">
      <stop offset="0%" stop-color="#FF9A4D" stop-opacity="0.14"/>
      <stop offset="60%" stop-color="#FF5C47" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="#0B1020" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="centerGlow" cx="60%" cy="60%" r="60%">
      <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.12"/>
      <stop offset="70%" stop-color="#8B5CF6" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="rightGlow" cx="85%" cy="45%" r="55%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.18"/>
      <stop offset="50%" stop-color="#8B5CF6" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#060912" stop-opacity="0"/>
    </radialGradient>

    <!-- Pattern -->
    <pattern id="gridPattern" width="40" height="40" patternUnits="userSpaceOnUse">
      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#FFFFFF" stroke-width="1" stroke-opacity="0.03"/>
      <circle cx="40" cy="0" r="1" fill="#FFFFFF" fill-opacity="0.08"/>
    </pattern>

    <!-- Filter for Glow -->
    <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="8" result="blur"/>
      <feComposite in="SourceGraphic" in2="blur" operator="over"/>
    </filter>

    <filter id="cardShadow" x="-10%" y="-10%" width="120%" height="130%">
      <feDropShadow dx="0" dy="12" stdDeviation="16" flood-color="#000000" flood-opacity="0.5"/>
    </filter>
  </defs>

  <!-- Background Base -->
  <rect width="1200" height="300" rx="16" fill="url(#bgGrad)"/>
  <rect width="1200" height="300" fill="url(#leftGlow)"/>
  <rect width="1200" height="300" fill="url(#centerGlow)"/>
  <rect width="1200" height="300" fill="url(#rightGlow)"/>
  <rect width="1200" height="300" fill="url(#gridPattern)"/>

  <!-- Border -->
  <rect x="1" y="1" width="1198" height="298" rx="15" fill="none" stroke="url(#borderGrad)" stroke-width="1.5"/>

  <!-- Left Content Area -->
  <g transform="translate(64, 0)">
    <!-- Pill Badge: Resana Ecosystem -->
    <g transform="translate(0, 42)">
      <rect width="210" height="26" rx="13" fill="#151B36" stroke="#8B5CF6" stroke-width="1" stroke-opacity="0.4"/>
      <circle cx="14" cy="13" r="4" fill="#38BDF8"/>
      <text x="26" y="17" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="11" font-weight="600" letter-spacing="1">RESANA AI PLATFORM</text>
    </g>

    <!-- Pill Badge: Legal Protection -->
    <g transform="translate(220, 42)">
      <rect width="180" height="26" rx="13" fill="#151B36" stroke="#FF9A4D" stroke-width="1" stroke-opacity="0.3"/>
      <circle cx="14" cy="13" r="4" fill="#FF9A4D"/>
      <text x="26" y="17" fill="#FF9A4D" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="11" font-weight="600" letter-spacing="0.8">LABOR RIGHTS SHIELD</text>
    </g>

    <!-- Logo & Title Row -->
    <g transform="translate(0, 86)">
      <!-- Separ Shield Mark (Official geometry scaled 1.25x) -->
      <g transform="translate(0, 0) scale(1.22)">
        <!-- Outer copper wing -->
        <path d="M41 21 Q32 19 24 22 V44 C24 59 30 69 39 76" fill="none" stroke="#FF9A4D" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
        <!-- Central gradient beam -->
        <path d="M50 34 V84" fill="none" stroke="url(#shieldGrad)" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
        <!-- Outer sky blue wing -->
        <path d="M59 21 Q68 19 76 22 V44 C76 59 70 69 61 76" fill="none" stroke="#38BDF8" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
      </g>

      <!-- Wordmark "separ" (Official Kalameh Black converted to vector path, scaled ~1.3x) -->
      <g transform="translate(118, 76) scale(1.3)">
        <path d="M1.6 -4.416 6.784 -12.544Q12.928 -9.216000000000001 18.688 -9.216000000000001Q21.888 -9.216000000000001 21.888 -10.176Q21.888 -10.624 21.088 -10.943999999999999Q20.288 -11.264 17.856 -11.904Q10.24 -13.696 7.008 -16.32Q3.7760000000000002 -18.944 3.7760000000000002 -23.616Q3.7760000000000002 -26.944 5.664000000000001 -29.536Q7.5520000000000005 -32.128 10.944 -33.568Q14.336 -35.008 18.752 -35.008Q22.336000000000002 -35.008 25.984 -33.952Q29.632 -32.896 32.576 -31.168L28.352 -22.528Q23.168 -24.768 18.752 -24.768Q17.6 -24.768 16.832 -24.416Q16.064 -24.064 16.064 -23.424Q16.064 -22.848 16.704 -22.656Q17.344 -22.464000000000002 20.16 -21.952Q27.2 -20.672 30.688000000000002 -17.824Q34.176 -14.976 34.176 -10.432Q34.176 -5.184 29.984 -2.112Q25.792 0.96 18.688 0.96Q13.76 0.96 9.376 -0.48Q4.992 -1.92 1.6 -4.416Z M36.928000000000004 -17.088Q36.928000000000004 -21.888 39.36 -26.016000000000002Q41.792 -30.144000000000002 45.92 -32.576Q50.048 -35.008 54.912000000000006 -35.008Q59.904 -35.008 63.80800000000001 -32.576Q67.712 -30.144000000000002 69.856 -26.016000000000002Q72.0 -21.888 72.0 -17.024Q72.0 -14.4 71.61600000000001 -12.352H48.768Q49.792 -10.816 51.392 -9.952000000000002Q52.992000000000004 -9.088000000000001 55.104 -9.088000000000001Q57.08800000000001 -9.088000000000001 58.400000000000006 -9.440000000000001Q59.712 -9.792 60.928000000000004 -10.752L69.888 -6.016Q67.328 -2.624 63.42400000000001 -0.8320000000000001Q59.52 0.96 54.912000000000006 0.96Q50.048 0.96 45.92 -1.504Q41.792 -3.968 39.36 -8.128Q36.928000000000004 -12.288 36.928000000000004 -17.088ZM55.104 -24.64Q53.120000000000005 -24.64 51.456 -23.712Q49.792 -22.784 48.768 -21.248H61.440000000000005Q60.416000000000004 -22.784 58.75200000000001 -23.712Q57.08800000000001 -24.64 55.104 -24.64Z M81.088 -17.024Q81.088 -24.96 84.416 -29.984Q87.744 -35.008 94.528 -35.008Q99.392 -35.008 103.52 -32.544000000000004Q107.648 -30.080000000000002 110.08 -25.952Q112.512 -21.824 112.512 -16.96Q112.512 -12.16 110.08 -8.032Q107.648 -3.904 103.52 -1.472Q99.392 0.96 94.528 0.96Q87.744 0.96 84.416 -4.064Q81.088 -9.088000000000001 81.088 -17.024ZM74.88 -34.048H85.12V-27.52L87.296 -28.416V12.672H74.88ZM100.096 -17.024Q100.096 -19.712 98.24000000000001 -21.567999999999998Q96.384 -23.424 93.696 -23.424Q91.00800000000001 -23.424 89.15200000000002 -21.567999999999998Q87.296 -19.712 87.296 -17.024Q87.296 -14.336 89.15200000000002 -12.48Q91.00800000000001 -10.624 93.696 -10.624Q96.384 -10.624 98.24000000000001 -12.48Q100.096 -14.336 100.096 -17.024Z M115.072 -17.088Q115.072 -21.888 117.504 -26.016000000000002Q119.936 -30.144000000000002 124.06400000000001 -32.576Q128.192 -35.008 133.056 -35.008Q139.84 -35.008 143.168 -29.984Q146.496 -24.96 146.496 -17.024Q146.496 -9.088000000000001 143.168 -4.064Q139.84 0.96 133.056 0.96Q128.192 0.96 124.06400000000001 -1.504Q119.936 -3.968 117.504 -8.096Q115.072 -12.224 115.072 -17.088ZM140.288 -17.024Q140.288 -19.712 138.43200000000002 -21.567999999999998Q136.57600000000002 -23.424 133.888 -23.424Q131.20000000000002 -23.424 129.34400000000002 -21.567999999999998Q127.48800000000001 -19.712 127.48800000000001 -17.024Q127.48800000000001 -14.336 129.34400000000002 -12.48Q131.20000000000002 -10.624 133.888 -10.624Q136.57600000000002 -10.624 138.43200000000002 -12.48Q140.288 -14.336 140.288 -17.024ZM142.464 -11.264 140.288 -10.24V-24.832H152.704V0.0H142.464ZM140.288 -23.808 142.464 -22.784V-34.048H152.704V-9.216000000000001H140.288Z M155.904 -34.048H166.144V-27.52L168.32000000000002 -28.416V0.0H155.904ZM176.38400000000001 -34.048H178.752V-22.656H172.544Q170.94400000000002 -22.656 169.632 -21.375999999999998Q168.32000000000002 -20.096 168.32000000000002 -18.432000000000002L162.11200000000002 -15.488Q162.11200000000002 -19.968 163.71200000000002 -24.256Q165.312 -28.544 168.544 -31.296Q171.776 -34.048 176.38400000000001 -34.048Z" fill="#F4F2EC"/>
      </g>

      <!-- Persian script indicator (سپر) -->
      <g transform="translate(365, 34)">
        <rect width="68" height="26" rx="6" fill="#151B36" stroke="#38BDF8" stroke-width="1" stroke-opacity="0.35"/>
        <text x="34" y="18" fill="#38BDF8" font-family="'Vazirmatn', -apple-system, BlinkMacSystemFont, Arial, sans-serif" font-size="14" font-weight="700" text-anchor="middle">سِپَر</text>
      </g>
    </g>

    <!-- Tagline -->
    <text x="0" y="210" fill="#F8FAFC" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="20" font-weight="600" letter-spacing="-0.2">
      Legal &amp; Employment Contract Intelligence for Job Seekers
    </text>

    <!-- Subtitle / Value Propositions -->
    <text x="0" y="240" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="14" font-weight="400">
      Automated Clause Review <tspan fill="#8B5CF6">·</tspan> Statutory Calculators <tspan fill="#8B5CF6">·</tspan> Labor Law RAG <tspan fill="#8B5CF6">·</tspan> Verified Lawyers
    </text>

    <!-- Architecture Badges -->
    <g transform="translate(0, 260)">
      <text fill="#64748B" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="11" font-weight="500">
        FASTAPI 0.142 <tspan fill="#475569">|</tspan> NEXT.JS 16 <tspan fill="#475569">|</tspan> KUBERNETES 1.37 <tspan fill="#475569">|</tspan> POSTGRESQL 18 + PGVECTOR
      </text>
    </g>
  </g>

  <!-- Right Visual Area / Feature Cards -->
  <g transform="translate(770, 46)">
    <!-- Ambient Shield Silhouette in Background -->
    <g transform="translate(240, -10) scale(2.6)" opacity="0.07">
      <path d="M41 21 Q32 19 24 22 V44 C24 59 30 69 39 76" fill="none" stroke="#FF9A4D" stroke-width="13" stroke-linecap="round"/>
      <path d="M50 34 V84" fill="none" stroke="#8B5CF6" stroke-width="13" stroke-linecap="round"/>
      <path d="M59 21 Q68 19 76 22 V44 C76 59 70 69 61 76" fill="none" stroke="#38BDF8" stroke-width="13" stroke-linecap="round"/>
    </g>

    <!-- Card 1: Contract Analysis -->
    <g filter="url(#cardShadow)">
      <rect x="0" y="0" width="360" height="96" rx="14" fill="url(#cardGrad1)" stroke="#38BDF8" stroke-width="1" stroke-opacity="0.3"/>

      <!-- Icon Container -->
      <rect x="16" y="16" width="38" height="38" rx="10" fill="#151B36" stroke="#38BDF8" stroke-width="1" stroke-opacity="0.4"/>
      <!-- Shield Mini Icon -->
      <path d="M28 26 L35 23 L42 26 V33 C42 38 35 41 35 41 C35 41 28 38 28 33 Z" fill="none" stroke="#38BDF8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>

      <!-- Card Title & Status -->
      <text x="66" y="32" fill="#FFFFFF" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="14" font-weight="600">Contract Safety Shield</text>
      <text x="66" y="48" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="11.5">Article 24, 34 &amp; 148 Verified</text>

      <!-- Status Tag -->
      <rect x="272" y="18" width="72" height="22" rx="11" fill="#064E3B" stroke="#10B981" stroke-width="0.8"/>
      <text x="308" y="33" fill="#34D399" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="11" font-weight="700" text-anchor="middle">98% SAFE</text>

      <!-- Progress bar -->
      <rect x="16" y="70" width="328" height="6" rx="3" fill="#0B1020"/>
      <rect x="16" y="70" width="310" height="6" rx="3" fill="url(#brandLinear)"/>
    </g>

    <!-- Card 2: Legal Consultation & Calculators -->
    <g transform="translate(20, 112)" filter="url(#cardShadow)">
      <rect x="0" y="0" width="340" height="88" rx="14" fill="url(#cardGrad1)" stroke="#8B5CF6" stroke-width="1" stroke-opacity="0.3"/>

      <!-- Icon Container -->
      <rect x="16" y="16" width="38" height="38" rx="10" fill="#151B36" stroke="#8B5CF6" stroke-width="1" stroke-opacity="0.4"/>
      <!-- Balance Scales Mini Icon -->
      <path d="M35 24 V40 M26 29 L35 26 L44 29 M24 35 L28 29 M42 29 L46 35" fill="none" stroke="#FF9A4D" stroke-width="2" stroke-linecap="round"/>

      <!-- Card Title & Status -->
      <text x="66" y="32" fill="#FFFFFF" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="14" font-weight="600">Statutory Entitlements</text>
      <text x="66" y="48" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="11.5">Severance, Eidi &amp; Overtime Engine</text>

      <!-- Badge -->
      <rect x="240" y="18" width="84" height="22" rx="11" fill="#312E81" stroke="#818CF8" stroke-width="0.8"/>
      <text x="282" y="33" fill="#A5B4FC" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="10.5" font-weight="600" text-anchor="middle">LAW-ALIGNED</text>

      <!-- Micro Tags -->
      <text x="66" y="72" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="11" font-weight="500">
        1403/1404 Directives <tspan fill="#64748B">|</tspan> RAG Search <tspan fill="#64748B">|</tspan> Confidential
      </text>
    </g>
  </g>
</svg>"""

# Validate XML
ET.fromstring(svg_content)
print("Valid XML!")
with open("brand/banner.svg", "w", encoding="utf-8") as f:
    f.write(svg_content)
print("Saved to brand/banner.svg")

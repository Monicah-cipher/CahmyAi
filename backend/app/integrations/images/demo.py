import hashlib
import html


class DemoImageProvider:
    name = "local-demo"

    def generate_svg(self, prompt: str, aspect_ratio: str) -> bytes:
        dimensions = {
            "1:1": (1024, 1024),
            "16:9": (1280, 720),
            "9:16": (720, 1280),
            "4:3": (1200, 900),
            "3:2": (1200, 800),
        }
        width, height = dimensions[aspect_ratio]
        digest = hashlib.sha256(prompt.encode()).hexdigest()
        color_a = f"#{digest[:6]}"
        color_b = f"#{digest[6:12]}"
        title = html.escape(prompt.strip()[:96])
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<defs><linearGradient id="background" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{color_a}"/><stop offset="1" stop-color="{color_b}"/></linearGradient></defs>
<rect width="100%" height="100%" fill="#17152D"/>
<circle cx="{width * 0.72}" cy="{height * 0.32}" r="{min(width, height) * 0.22}" fill="url(#background)" opacity=".85"/>
<circle cx="{width * 0.28}" cy="{height * 0.72}" r="{min(width, height) * 0.18}" fill="{color_b}" opacity=".55"/>
<rect x="8%" y="8%" width="84%" height="84%" rx="36" fill="url(#background)" opacity=".18" stroke="#ffffff" stroke-opacity=".35"/>
<text x="50%" y="47%" text-anchor="middle" fill="#ffffff" font-family="sans-serif" font-size="{max(22, min(width, height) // 28)}">{title}</text>
<text x="50%" y="55%" text-anchor="middle" fill="#ffffff" fill-opacity=".72" font-family="sans-serif" font-size="{max(14, min(width, height) // 52)}">LOCAL DEMO · NOT AI-GENERATED</text>
</svg>"""
        return svg.encode("utf-8")

import sys
import re

path = r'C:\Users\LENONO\OneDrive\Bureau\assistant\nao-os\dashboard\static\app.js'
with open(path, 'r', encoding='utf-8', errors='ignore') as f:
    content = f.read()

# Remove the broken function
content = re.sub(r'async function loadSmartRouterScores\(\) \{.*', '', content, flags=re.DOTALL)

# Add the correct function
correct_fn = """
async function loadSmartRouterScores() {
  try {
    const r = await fetch(`${API}/api/smart_router/scores`, {credentials:'include'});
    const data = await r.json();
    const container = document.getElementById('ai-scores-container');
    if (!container) return;
    if (Object.keys(data).length === 0) {
        container.innerHTML = '<div class="empty">Aucun score disponible</div>';
        return;
    }
    
    let html = '<table class="data-table"><thead><tr><th>Tâche</th><th>OpenAI</th><th>Anthropic</th><th>DeepSeek</th><th>Gagnant</th></tr></thead><tbody>';
    
    for (const [task, scores] of Object.entries(data)) {
        const o = scores.openai || 0;
        const a = scores.anthropic || 0;
        const d = scores.deepseek || 0;
        
        let best = 'OpenAI';
        let maxScore = o;
        if (a > maxScore) { best = 'Anthropic'; maxScore = a; }
        if (d > maxScore) { best = 'DeepSeek'; maxScore = d; }
        
        let color = best === 'OpenAI' ? '#22c55e' : (best === 'Anthropic' ? '#3b82f6' : '#a855f7');
        
        html += `<tr>
            <td style="font-weight:600; text-transform: capitalize;">${task.replace('email_', '')}</td>
            <td style="font-family:monospace; color:${best==='OpenAI'?color:''} ">${parseFloat(o).toFixed(3)}</td>
            <td style="font-family:monospace; color:${best==='Anthropic'?color:''} ">${parseFloat(a).toFixed(3)}</td>
            <td style="font-family:monospace; color:${best==='DeepSeek'?color:''} ">${parseFloat(d).toFixed(3)}</td>
            <td><span class="route-tag AUTO" style="background-color:${color}20; color:${color}">${best}</span></td>
        </tr>`;
    }
    html += '</tbody></table>';
    container.innerHTML = html;
  } catch(e) {
    console.error(e);
  }
}
"""

with open(path, 'w', encoding='utf-8') as f:
    f.write(content.strip() + '\n' + correct_fn)

print('Fixed app.js successfully.')

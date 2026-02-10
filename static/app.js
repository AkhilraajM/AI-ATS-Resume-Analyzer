const analyzeBtn = document.getElementById('analyzeBtn');
const clearBtn = document.getElementById('clearBtn');

// Keyword lists used for simple client-side matching when agent output is missing
const KEYWORDS = {
  languages: ['python','java','c\+\+','c#','javascript','typescript','sql','bash','go','rust','scala','kotlin'],
  platforms: ['aws','azure','gcp','databricks','spark','apache spark','airflow','lakehouse','databricks','carla'],
  tools: ['docker','kubernetes','terraform','helm','ansible','git','jenkins','airflow','spark','prometheus'],
  databases: ['mysql','postgresql','postgres','snowflake','cassandra','mongodb','redis','rds']
};

function normalizeText(s){ return (s||'').toLowerCase(); }

function findKeywordsInText(text, list){
  const t = normalizeText(text);
  const found = [];
  list.forEach(k => {
    const token = k.replace(/\+/g,'\\+');
    const re = new RegExp('\\b'+token+'\\b','i');
    if (re.test(t)) found.push(k.replace(/\\\\\+/g,'+'));
  });
  return found;
}

function computeMatches(resumeText, jdText){
  const reqLangs = findKeywordsInText(jdText, KEYWORDS.languages);
  const reqPlatforms = findKeywordsInText(jdText, KEYWORDS.platforms);
  const reqTools = findKeywordsInText(jdText, KEYWORDS.tools);
  const reqDBs = findKeywordsInText(jdText, KEYWORDS.databases);

  const matchedLangs = reqLangs.filter(k => new RegExp('\\b'+k.replace(/\+/g,'\\+')+'\\b','i').test(resumeText));
  const matchedPlatforms = reqPlatforms.filter(k => new RegExp('\\b'+k.replace(/\+/g,'\\+')+'\\b','i').test(resumeText));
  const matchedTools = reqTools.filter(k => new RegExp('\\b'+k.replace(/\+/g,'\\+')+'\\b','i').test(resumeText));
  const matchedDBs = reqDBs.filter(k => new RegExp('\\b'+k.replace(/\+/g,'\\+')+'\\b','i').test(resumeText));

  const missingLangs = reqLangs.filter(k => !matchedLangs.includes(k));
  const missingPlatforms = reqPlatforms.filter(k => !matchedPlatforms.includes(k));
  const missingTools = reqTools.filter(k => !matchedTools.includes(k));
  const missingDBs = reqDBs.filter(k => !matchedDBs.includes(k));

  const matched_keywords = [].concat(matchedLangs, matchedPlatforms, matchedTools, matchedDBs);

  // simple score: percent of required keywords matched
  const totalReq = (reqLangs.length + reqPlatforms.length + reqTools.length + reqDBs.length) || 0;
  const score = totalReq ? Math.round((matched_keywords.length / totalReq) * 100) : 0;

  return {
    matched_keywords,
    missing_languages: missingLangs,
    missing_platforms: missingPlatforms,
    missing_tools: missingTools,
    missing_databases: missingDBs,
    ats_score: score
  };
}

function populateFromAgent(data) {
  // Reset previous dynamic outputs
  document.getElementById('score').textContent = '-';
  document.getElementById('agentScore').textContent = '-';
  document.getElementById('matched').textContent = '-';
  document.getElementById('missing').innerHTML = '';
  document.getElementById('recs').innerHTML = '';
  const oldResume = document.getElementById('optimizedResume'); if (oldResume) oldResume.remove();
  const oldAgentOut = document.getElementById('agentOutput'); if (oldAgentOut) oldAgentOut.remove();
  const profileSection = document.getElementById('profileSection'); if (profileSection) { profileSection.classList.add('hidden'); document.getElementById('profileContent').innerHTML = ''; }

  // Display ATS score - prefer ats_technical_match_percentage from agent
  let displayScore = data.ats_score ?? 0;
  let agentScore = displayScore;

  if (data.ats_technical_match_percentage != null) {
    agentScore = data.ats_technical_match_percentage;
    displayScore = agentScore;
  }

  // fallback: nested agent object
  if (data.agent && typeof data.agent === 'object' && data.agent.ats_technical_match_percentage != null) {
    agentScore = data.agent.ats_technical_match_percentage;
    displayScore = agentScore;
  }

  document.getElementById('score').textContent = displayScore + '%';
  document.getElementById('agentScore').textContent = agentScore + '%';
  // Prefer showing the agent's original summary block if present.
  const agentText = (typeof data.agent === 'string' ? data.agent : (data.agent && data.agent.raw_output) || data.raw_output) || '';
  const agentSummaryNode = document.getElementById('agentSummary');
  const matchedNode = document.getElementById('matched');
  const missingNode = document.getElementById('missing');

  function extractAgentSummaryBlock(s){
    if(!s) return null;
    // Look for a block that starts with 'Matched Keywords' and includes 'Missing Databases'
    const re = /(Matched Keywords[\s\S]*?Missing Databases[\s\S]*?)(?:\n{2,}|$)/i;
    const m = s.match(re);
    if(m && m[1]) return m[1].trim();
    // Fallback: look for 'Matched Keywords' through end of 'Missing' section
    const re2 = /(Matched Keywords[\s\S]*?Missing Keywords[\s\S]*?)(?:\n{2,}|$)/i;
    const m2 = s.match(re2);
    return m2 && m2[1] ? m2[1].trim() : null;
  }

  const agentSummary = extractAgentSummaryBlock(agentText);
  if (agentSummary) {
    // Show the raw agent summary instead of the broken-down matched/missing UI
    agentSummaryNode.style.display = 'block';
    agentSummaryNode.textContent = agentSummary;
    matchedNode.textContent = '-';
    missingNode.innerHTML = '';
  } else {
    // No agent summary found — fall back to existing structured fields
    agentSummaryNode.style.display = 'none';
    const missingLanguages = (data.missing_languages || (data.agent && data.agent.missing_languages) || []).join(', ') || 'None';
    const missingPlatforms = (data.missing_platforms || (data.agent && data.agent.missing_platforms) || []).join(', ') || 'None';
    const missingTools = (data.missing_tools || (data.agent && data.agent.missing_tools) || []).join(', ') || 'None';
    const missingDatabases = (data.missing_databases || (data.agent && data.agent.missing_databases) || []).join(', ') || 'None';

    matchedNode.textContent = (data.matched_keywords && data.matched_keywords.length) ? data.matched_keywords.join('\n') : '-';
    missingNode.innerHTML = `\n      <div><strong>Missing Languages:</strong> ${missingLanguages}</div>\n      <div><strong>Missing Platforms:</strong> ${missingPlatforms}</div>\n      <div><strong>Missing Tools:</strong> ${missingTools}</div>\n      <div><strong>Missing Databases:</strong> ${missingDatabases}</div>\n    `;
  }

  // Display recommendations from agent
  const recs = document.getElementById('recs');
  recs.innerHTML = '';
  const recSource = data.recommendations || (data.agent && data.agent.recommendations) || [];
  recSource.forEach(r => {
    const li = document.createElement('li');
    li.textContent = r;
    recs.appendChild(li);
  });

  // Display optimized resume if available (either top-level or agent.raw_output)
  const resumeText = data.resume_optimized || (data.agent && data.agent.raw_output) || data.raw_output;
  if (resumeText) {
    const resumeDiv = document.getElementById('optimizedResume') || document.createElement('div');
    resumeDiv.id = 'optimizedResume';
    resumeDiv.className = 'card';
    resumeDiv.style.marginTop = '20px';

    const title = document.createElement('h3');
    title.textContent = 'Optimized Resume';
    title.style.color = 'var(--accent)';
    title.style.margin = '0 0 12px 0';

    const content = document.createElement('pre');
    content.style.whiteSpace = 'pre-wrap';
    content.style.wordWrap = 'break-word';
    content.style.backgroundColor = 'rgba(255,255,255,0.02)';
    content.style.padding = '12px';
    content.style.borderRadius = '8px';
    content.style.fontSize = '13px';
    content.style.lineHeight = '1.6';
    content.style.color = 'var(--muted)';

    let text = resumeText;
    if (typeof text === 'object') text = JSON.stringify(text, null, 2);
    if (typeof text === 'string') {
      text = text.replace(/\\n/g, '\n').replace(/\\t/g, '\t');
      // Remove duplicated leading headers like "Optimized Resume\nin plain text format..."
      text = text.replace(/OPTIMIZED RESUME[\s\S]{0,80}?(in plain text format[\s\S]*?:)?\s*/i, '');
      // If the text starts with an exact duplicate header, trim it
      text = text.replace(/^Optimized Resume\s*\n+/i, '');
    }
    content.textContent = text;

    resumeDiv.appendChild(title);
    resumeDiv.appendChild(content);
    document.getElementById('results').appendChild(resumeDiv);
  }

  // Attempt to extract an ATS percentage from free-form text if structured fields are zero
  if ((agentScore === 0 || displayScore === 0) && (data.raw_output || (data.agent && typeof data.agent === 'string' && data.agent) || (data.agent && data.agent.raw_output))) {
    const txt = (data.raw_output || (typeof data.agent === 'string' ? data.agent : (data.agent && data.agent.raw_output))) || '';
    const extractPercentageFromText = (s) => {
      if (!s) return null;
      // common patterns
      const pat1 = /ATS\s*(?:Technical\s*Match\s*Percentage|Technical\s*Match|Score)\s*[:\-]?\s*(\d{1,3})\s*%/i;
      const m1 = s.match(pat1);
      if (m1) return Number(m1[1]);
      const m2 = s.match(/(\d{1,3})\s*%/);
      if (m2) return Number(m2[1]);
      const m3 = s.match(/ATS\s*Score\s*[:\-]?\s*(\d{1,3})/i);
      if (m3) return Number(m3[1]);
      return null;
    };

    const p = extractPercentageFromText(txt);
    if (p != null && !isNaN(p)) {
      agentScore = p;
      displayScore = p;
      document.getElementById('score').textContent = displayScore + '%';
      document.getElementById('agentScore').textContent = agentScore + '%';
    }
  }

  document.getElementById('results').classList.remove('hidden');
}

// Agent JSON paste UI removed per user request. All parsing now comes from server `/api/analyze` or
// client-side JD/resume matching when agent output lacks matched keywords.

async function analyze() {
  analyzeBtn.disabled = true;
  analyzeBtn.textContent = 'Analyzing...';
  const resume = document.getElementById('resume').value;
  const jd = document.getElementById('jd').value;

  try {
    const res = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ resume, jd })
    });
    let data = await res.json();

    // If agent didn't provide matched keywords, compute simple matches from JD/resume
    const noMatched = !data.matched_keywords || data.matched_keywords.length === 0;
    const hasJD = jd && jd.trim().length > 0;
    if (noMatched && hasJD) {
      const computed = computeMatches(resume, jd);
      data.matched_keywords = computed.matched_keywords;
      data.missing_languages = computed.missing_languages;
      data.missing_platforms = computed.missing_platforms;
      data.missing_tools = computed.missing_tools;
      data.missing_databases = computed.missing_databases;
      data.ats_score = data.ats_score || computed.ats_score;
    }

    populateFromAgent(data);
  } catch (err) {
    alert('Error analyzing text — is the server running?');
    console.error(err);
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = 'Analyze';
  }
}

function clearAll(){
  document.getElementById('resume').value = '';
  document.getElementById('jd').value = '';
  document.getElementById('results').classList.add('hidden');
}

analyzeBtn.addEventListener('click', analyze);
clearBtn.addEventListener('click', clearAll);
/* General food-planning guidance for healthy adults. No nutrition prescription.
 * The caller supplies only sessions assigned to the requested calendar day.
 * Source rationale and review boundaries: docs/TRAINING_FUEL_GUIDANCE.md.
 */
(function (root) {
  'use strict';

  const sources = Object.freeze({
    'acsm-and-dc-2016': Object.freeze({
      label: '2016 sports nutrition position statement',
      url: 'https://pubmed.ncbi.nlm.nih.gov/26891166/'
    }),
    'ais-exercise-fueling': Object.freeze({
      label: 'AIS exercise fueling guidance',
      url: 'https://www.ausport.gov.au/ais/nutrition/supplements/group_a/sports-foods2/sports-drink/how-and-when-do-i-use-it'
    }),
    'asc-recovery': Object.freeze({
      label: 'ASC recovery guidance',
      url: 'https://www.ausport.gov.au/clearinghouse/evidence/sports-performance-recovery'
    }),
    'sda-recovery': Object.freeze({
      label: 'Sports Dietitians Australia recovery guidance',
      url: 'https://www.sportsdietitians.com.au/wp-content/uploads/2020/07/Recovery-Nutrition.pdf'
    })
  });

  function clean(value, limit) {
    return typeof value === 'string' ? value.replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, limit) : '';
  }

  function session(input) {
    if (!input || typeof input !== 'object' || Array.isArray(input)) return null;
    const sport = clean(input.sport, 30).toLowerCase();
    const role = clean(input.role, 40).toLowerCase();
    const minutes = Number.isFinite(input.minutes) && input.minutes > 0 && input.minutes <= 1440
      ? Math.round(input.minutes * 10) / 10 : null;
    const effort = Number.isFinite(input.effort) && input.effort >= 1 && input.effort <= 10 ? input.effort : null;
    let kind = 'generic';
    if (sport === 'strength') kind = 'strength';
    if (sport === 'climbing') kind = 'climbing';
    if (sport === 'running') {
      kind = role === 'walk' || role === 'recovery' ? 'easy'
        : minutes !== null && minutes > 60 ? 'longer'
        : role === 'quality' || (input.done === true && (role === 'recorded' || !role) && effort !== null && effort >= 7) ? 'quality'
        : role === 'recorded' || !role ? (effort !== null && effort <= 4 ? 'easy' : 'generic') : 'easy';
    }
    return {
      sport: sport === 'strength' ? 'Strength' : sport === 'running' ? 'Running' : sport === 'climbing' ? 'Climbing' : 'Training',
      name: clean(input.name, 100), role, minutes, kind,
      done: input.done === true, durationEstimated: input.durationEstimated === true
    };
  }

  function describe(item) {
    const duration = item.minutes === null ? (item.done ? 'duration not recorded' : 'duration not supplied')
      : item.minutes + ' min ' + (item.durationEstimated ? 'estimated' : item.done ? 'recorded' : 'planned');
    return item.sport + (item.name ? ': ' + item.name : '') + ' · ' + duration;
  }

  function forDay(input) {
    const day = input && typeof input === 'object' ? input : {};
    const sessions = (Array.isArray(day.sessions) ? day.sessions : []).map(session).filter(Boolean);
    const unassigned = Number.isInteger(day.unassignedCount) && day.unassignedCount > 0 ? day.unassignedCount : 0;
    const notes = [];
    const sourceIds = ['acsm-and-dc-2016', 'asc-recovery'];
    const base = {
      date: clean(day.date, 10),
      day: Number.isInteger(day.day) && day.day >= 0 && day.day <= 6 ? day.day : null,
      sessionCount: sessions.length,
      kind: 'rest', title: '', summary: '', before: '', during: '', after: '', notes, sourceIds
    };

    if (!sessions.length) {
      base.kind = unassigned ? 'unscheduled' : day.hasPlan === true ? 'rest' : 'no-plan';
      base.title = unassigned ? 'Check your training calendar' : day.hasPlan === true ? 'Recovery day' : 'Everyday fueling';
      base.summary = unassigned ? 'No session is assigned here; some workouts still need a day.'
        : day.hasPlan === true ? 'No workout is assigned to this day. Regular meals still support recovery.'
        : 'Add or schedule training to see guidance for a particular session.';
      base.before = 'Keep regular meals and snacks that meet your needs; an empty calendar is not a reason to skip food.';
      base.during = 'Keep fluids available through the day. No session-specific fueling plan is inferred.';
      base.after = 'Continue varied meals with carbohydrate, protein and other nourishing foods, including on rest days.';
      if (unassigned) notes.push('Schedule the unassigned workouts in My Plan; this day does not include them yet.');
      return base;
    }

    base.kind = sessions.length > 1 ? 'multiple' : sessions[0].kind;
    base.title = {
      strength: 'Strength day', climbing: 'Climbing day', easy: 'Easy movement day',
      quality: 'Quality run day', longer: 'Longer run day', multiple: 'Multiple sessions', generic: 'Training day'
    }[base.kind];
    if (sessions.length === 1 && sessions[0].done && sessions[0].kind === 'quality' && sessions[0].role !== 'quality') base.title = 'Harder run day';
    if (sessions.length === 1 && sessions[0].sport === 'Running' && sessions[0].kind === 'generic') base.title = 'Running day';
    base.summary = sessions.map(describe).join('; ') + '.';
    base.before = 'Plan a familiar meal or snack before training, with carbohydrate for fuel and enough time to feel comfortable.';
    base.during = 'Keep water available and use comfortable breaks to drink. Match fluids to the conditions and your usual needs.';
    base.after = 'Include carbohydrate, protein and fluids in your next meal or snack to support recovery.';
    sourceIds.push('ais-exercise-fueling', 'sda-recovery');

    if (base.kind === 'strength') {
      base.before = 'Give your strength session a meal or snack beforehand; include carbohydrate rather than focusing only on protein.';
      base.after = 'Include a protein-containing food plus carbohydrate in your next meal or snack, and continue regular meals through the day.';
    } else if (base.kind === 'climbing') {
      base.before = 'Arrive with a familiar meal or snack on board, and pack food and water if the visit spans a usual meal.';
      base.during = 'Use safe breaks on the ground for food and fluids. A climbing visit includes rests; its length alone does not set a fuel dose.';
    } else if (base.kind === 'easy') {
      base.before = 'Fit the easy session around regular meals; have a familiar snack if you are hungry or a meal is some time away.';
      base.during = 'Keep water available. A short easy session usually fits around ordinary meals; no sports product is automatically required.';
    } else if (base.kind === 'quality') {
      base.before = 'Include familiar carbohydrate before the harder work. Leave time to digest and avoid trying unfamiliar fuel on a demanding day.';
      base.during = sessions[0].minutes !== null && sessions[0].minutes >= 45
        ? 'Have fluids accessible during recovery breaks. For sustained harder work, practice a tolerated carbohydrate option if useful.'
        : 'Have fluids accessible during recovery breaks. A sports product is not automatically needed for a short session.';
    } else if (base.kind === 'longer') {
      base.before = 'Plan a familiar carbohydrate-containing meal or snack before this longer run, and prepare food and drink you can carry or access.';
      base.during = 'Practice taking tolerated carbohydrate-containing food or drink during the run, with fluids suited to the conditions. Individual needs vary.';
    } else if (base.kind === 'multiple') {
      base.before = 'Plan meals, snacks and fluid access around each session; do not let a busy training day crowd out eating.';
      base.during = 'Use breaks to drink and eat when needed. Consider each session separately rather than treating their combined minutes as one continuous workout.';
      base.after = 'Between sessions, make time for carbohydrate, protein and fluids. If the gap is short, prepare an easy-to-tolerate snack or meal in advance.';
    }

    const longerRun = sessions.some(item => item.sport === 'Running' && item.minutes !== null && item.minutes > 60 && item.role !== 'walk' && item.role !== 'recovery');
    if (sessions.length > 1 && longerRun) notes.push('For the longer run, prepare a familiar carbohydrate option to use during that session.');
    if (sessions.some(item => item.sport === 'Climbing') && sessions.length > 1) notes.push('For climbing, eat and drink only during safe breaks on the ground.');
    if (sessions.some(item => item.minutes !== null && item.minutes > 60) && !longerRun) notes.push('For a longer visit, carry a familiar snack and leave room for usual meals; elapsed time does not define continuous work.');
    if (sessions.some(item => item.minutes === null)) notes.push('A session duration is missing, so no longer-session requirement is inferred from its name or goal.');
    if (sessions.some(item => item.durationEstimated)) notes.push('Estimated session time is a planning aid, not measured exercise or a measure of energy needs.');
    if (sessions.every(item => item.done)) notes.push('These sessions are recorded as completed. Before and during tips describe preparation; continue recovery meals and fluids.');
    if (unassigned) notes.push('Unassigned workouts are excluded until they have a calendar day.');
    notes.push('Use familiar foods that fit your dietary needs. A sports dietitian can individualize fueling and fluid plans.');
    return base;
  }

  root.STRIDE_FUEL = Object.freeze({ version: 1, forDay, sources });
})(globalThis);

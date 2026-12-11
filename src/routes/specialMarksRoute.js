'use strict';

const express = require('express');
const {
  SPECIAL_MARKS_REGISTRY_VERSION,
  listApplicableMarks,
  markApplies,
  inferProgramDenomination,
  inferProgramMetal,
  serializeMark,
} = require('../data/specialMarksRegistry');

const router = express.Router();

router.get('/', (req, res) => {
  const textFields = ['program', 'metal', 'finish', 'mint', 'denomination'];
  if (textFields.some(field => req.query[field] != null
    && (typeof req.query[field] !== 'string' || req.query[field].length > 100))) {
    return res.status(400).json({ error: 'Special-mark lookup context is invalid' });
  }
  // The web form always sends year/weight, empty when the user left them blank.
  const year = req.query.year === '' ? undefined : req.query.year;
  const weight = req.query.weight === '' ? undefined : req.query.weight;
  if ((year != null && (typeof year !== 'string' || !/^\d{4}$/.test(year)))
    || (weight != null && (typeof weight !== 'string'
      || !/^\d{1,3}(?:\.\d{1,6})?$/.test(weight)
      || Number(weight) <= 0 || Number(weight) > 100))) {
    return res.status(400).json({ error: 'Special-mark lookup context is invalid' });
  }
  if (!req.query.program) {
    return res.json({ registryVersion: SPECIAL_MARKS_REGISTRY_VERSION, marks: [] });
  }
  const resolvedMetal = req.query.metal || inferProgramMetal(req.query.program);
  const context = {
    program: req.query.program,
    year,
    metal: resolvedMetal,
    weight,
    finish: req.query.finish,
    mint: req.query.mint,
    denomination: req.query.denomination || inferProgramDenomination(req.query.program, resolvedMetal),
  };
  const marks = listApplicableMarks(context)
    .filter(mark => markApplies(mark, context, true))
    .map(serializeMark);
  return res.json({
    registryVersion: SPECIAL_MARKS_REGISTRY_VERSION,
    resolvedMetal,
    requiresSelection: marks.length > 1,
    marks,
  });
});

module.exports = router;

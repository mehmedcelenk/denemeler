import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import { getCourseCatalogBySubject } from '../src/data/course-catalog.ts';
import { hasValidCourses, needsTerms, termsValid, SETUP_STEPS, type SetupContext } from '../src/features/welcome/profile-setup.ts';
import { getSubjectsForProgram } from '../src/features/welcome/profile-screen.ts';

test('setup validates catalog courses and requires a term per selected subject', () => {
  const subjects = getSubjectsForProgram('AOIHL');
  const multi = subjects.filter(subject => getCourseCatalogBySubject(subject.id).length > 1).slice(0, 2);
  assert.equal(multi.length, 2);
  const courses = new Set([getCourseCatalogBySubject(multi[0]!.id)[0]!.ders]);
  const ctx: SetupContext = { mode: 'AOIHL', subjects, selectedSubjects: new Set(multi.map(subject => subject.id)), selectedCourses: courses };
  assert.equal(hasValidCourses(subjects, ['invalid']), false);
  assert.equal(hasValidCourses(subjects, [...courses]), true);
  assert.equal(needsTerms(ctx), true);
  assert.equal(termsValid(ctx), false);
  courses.add(getCourseCatalogBySubject(multi[1]!.id)[0]!.ders);
  assert.equal(termsValid(ctx), true);
});

test('single course subjects skip the terms step', () => {
  const subjects = getSubjectsForProgram('TYT');
  const subject = subjects.find(item => getCourseCatalogBySubject(item.id).length === 1)!;
  const ctx: SetupContext = { mode: 'TYT', subjects, selectedSubjects: new Set([subject.id]), selectedCourses: new Set([getCourseCatalogBySubject(subject.id)[0]!.ders]) };
  assert.equal(needsTerms(ctx), false);
  assert.equal(termsValid(ctx), true);
  assert.deepEqual(SETUP_STEPS.filter(step => step.isApplicable(ctx)).map(step => step.id), ['program', 'subjects']);
});

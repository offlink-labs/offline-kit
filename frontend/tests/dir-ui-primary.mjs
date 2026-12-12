import assert from 'node:assert/strict';

// White on graphite black gives a contrast ratio above 19:1.
export const primary=async control=>{
  const css=await control.evaluate(node=>{
    const s=getComputedStyle(node);
    return [s.backgroundColor,s.color,s.borderTopLeftRadius,s.borderTopRightRadius,s.borderBottomLeftRadius,s.borderBottomRightRadius];
  });
  assert.deepEqual(css,['rgb(11, 11, 12)','rgb(255, 255, 255)',...Array(4).fill('999px')]);
};

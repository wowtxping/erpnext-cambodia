/* Run in a browser after the real dashboard JS has rendered. */
window.auditQAMobile = function () {
 const issues = [], root = document.querySelector('.wqd-wrap');
 const mobile = innerWidth <= 767;
 const visible = e => !!(e.getBoundingClientRect().width && e.getBoundingClientRect().height);
 const box = e => e.getBoundingClientRect();
 if (!root) return {pass:false,issues:['dashboard missing']};
 if (document.documentElement.scrollWidth > innerWidth + 1) issues.push('page overflows viewport');
 for (const cell of root.querySelectorAll('.wqd-table td')) {
  const a=box(cell), b=box(cell.closest('.wqd-card'));
  if (visible(cell) && (a.right>b.right+1 || a.left<b.left-1)) issues.push('ranking metric clipped: '+cell.textContent.trim());
 }
 for (const label of mobile ? root.querySelectorAll('.wqd-defect .n') : []) {
  if (label.scrollWidth>label.clientWidth+1 || getComputedStyle(label).textOverflow==='ellipsis' && mobile && getComputedStyle(label).whiteSpace==='nowrap') issues.push('defect label truncated: '+label.textContent);
 }
 if (mobile) {
  for (const field of root.querySelectorAll('.wqd-top input,.wqd-top select,.wqd-top button')) {
   if(visible(field) && box(field).height<43) issues.push('touch target too small: '+field.className);
  }
  if ([...root.querySelectorAll('.wqd-from,.wqd-to')].some(e=>!e.closest('label'))) issues.push('date labels missing');
 }
 return {pass:!issues.length,issues,mobile,width:innerWidth,rankingRows:root.querySelectorAll('.wqd-table tbody tr').length,defects:root.querySelectorAll('.wqd-defect').length};
};

export const today = () => new Date().toISOString().slice(0, 10);
export const money = value => new Intl.NumberFormat('en-IN').format(Number(value || 0));
export const roleLabel = role => ({ FACULTY: 'FACULTY', HOD: 'HOD', PRINCIPAL: 'PRINCIPAL' }[role] || role || 'FACULTY');

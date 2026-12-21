document.addEventListener('DOMContentLoaded', () => {
    const branch = document.querySelector('select[name="branch"]');
    const faculty = document.querySelector('select[name="faculty"]');
    const department = document.querySelector('select[name="department"]');
    if (branch && faculty && department) {
        const faculties = Array.from(faculty.options);
        const departments = Array.from(department.options);
        function refresh(field, options, allowed, disabled) {
            const previous = field.value;
            const filtered = options.filter(option => !option.value || allowed(option));
            field.replaceChildren(...filtered);
            field.value = filtered.some(option => option.value === previous) ? previous : '';
            field.disabled = disabled || filtered.length < 2;
        }
        function updateDepartments() {
            const ids = new Set(Array.from(faculty.options, option => option.value));
            refresh(department, departments, option =>
                faculty.value ? option.dataset.faculty === faculty.value : ids.has(option.dataset.faculty),
                faculty.disabled || (faculty.required && !faculty.value));
        }
        function updateFaculties() {
            refresh(faculty, faculties, option =>
                !branch.value || option.dataset.branch === branch.value, branch.required && !branch.value);
            updateDepartments();
        }
        branch.addEventListener('change', updateFaculties);
        faculty.addEventListener('change', updateDepartments);
        updateFaculties();
    }
    const kind = document.querySelector('select[name="kind"]');
    if (!kind) return;
    const filters = kind.closest('.filters');
    function updateIndices() {
        const hide = kind.value !== 'article' && !(filters && !kind.value);
        for (const name of ['vak', 'rinc']) {
            const field = kind.form.elements.namedItem(name);
            if (!field) continue;
            field.disabled = hide;
            const row = field.closest('.form-row, .field, label');
            if (row) row.style.display = hide ? 'none' : '';
        }
    }
    kind.addEventListener('change', updateIndices);
    updateIndices();
});

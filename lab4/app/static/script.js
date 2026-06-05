document.addEventListener('click', function (event) {
    const openButton = event.target.closest('[data-dialog-id]');
    if (openButton) {
        const dialog = document.getElementById(openButton.dataset.dialogId);
        if (dialog) {
            dialog.showModal();
        }
    }

    const closeButton = event.target.closest('[data-close-dialog]');
    if (closeButton) {
        const dialog = closeButton.closest('dialog');
        if (dialog) {
            dialog.close();
        }
    }
});

/* Shows push reminders. It does not cache anything. */
self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = {};
  }
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
      // The open app already shows this reminder.
      if (windows.some((w) => w.visibilityState === 'visible')) return undefined;
      return self.registration.showNotification(data.title || 'NutriSync reminder', {
        body: data.body || '',
        tag: data.id,
        icon: '/favicon.svg',
        data: { link: data.link },
      });
    }),
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const link = event.notification.data && event.notification.data.link;
  const path = typeof link === 'string' && link.startsWith('/app') ? link : '/app';
  event.waitUntil(
    self.clients.matchAll({ type: 'window' }).then((windows) => {
      const open = windows[0];
      return open ? open.focus().then((w) => w.navigate(path)) : self.clients.openWindow(path);
    }),
  );
});

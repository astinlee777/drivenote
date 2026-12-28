/* 방문 수 집계: 경로와 유입 도메인만 grepmoney 통계로 보낸다(쿠키 없음) */
(function () {
  if (location.hostname !== 'car.grepmoney.com') return;
  var ref = '';
  try { ref = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) {}
  fetch('https://grepmoney.com/api/v1/stats/hit', {
    method: 'POST', mode: 'no-cors', keepalive: true,
    body: JSON.stringify({ path: location.pathname, referrer: ref })
  }).catch(function () {});
})();

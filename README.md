# 그렙머니 오토 (car.grepmoney.com)

Cloudflare Pages 정적 사이트. 글 원고는 posts/에 마크다운으로 관리하고,
빌드하면 글마다 개별 URL이 생기는 구조로 확장한다.

## 규칙
- 사진은 제조사 공식 이미지만 사용, 기자 촬영 사진 금지
- 번호판 가림, 사진마다 출처 표기
- 인플루언서 글 복사 금지, 바이럴 주제만 참고해 오리지널 작성
- 발행은 하루 3~5개씩 나눠서 (한 번에 대량 공개 금지)

## 배포
- GitHub 저장소 연결 후 Cloudflare Pages 자동 배포
- 커스텀 도메인: car.grepmoney.com

## 빌드
- 글: `site/posts.js`를 고친 뒤 `python build_posts.py`. 글 페이지, 목록, 홈의 글 카드, posts-list.js·posts-body.js, sitemap.xml, rss.xml, llms.txt, llms-full.txt를 다시 만듭니다.
- 차종: `build_cars.py`의 `CARS`를 고친 뒤 `python build_cars.py`. 차종 11쪽(싼타페는 순위 밖)과 `/cars/` 비교표를 다시 만듭니다. 글 제목을 바꿨다면 이것도 함께 실행합니다.
- 계산기·비교·이달의 차 값: `python build_tools.py`(차종 빌드 포함). `build_posts.py` 다음에 실행합니다. 이달의 차 값은 글 5·23·14·17의 첫 표를 읽으므로 네 글을 모두 같은 달로 고친 뒤 실행해야 합니다.
- 전기차 보조금 표: `build_tools.py`의 `EVS` 2027 칸과 `GUIDE`를 채우면 공개되고, 그 전에는 `drafts/`에만 만듭니다.
- `build_seo.py`는 옛 버전이라 실행하지 않습니다.
- 함께 생성되는 파일: `site/posts-list.js`(홈 목록용 메타·이미지 치수, 홈이 직접 로드)와 `site/posts-body.js`(본문, 홈 검색·모달에서 지연 로딩). 둘 다 자동 생성 파일이므로 직접 고치지 말고 `site/posts.js`를 수정한 뒤 다시 실행하세요.
- 본문 문법: `■ 소제목`, `==형광펜==`, `[사진: 경로 | 출처 | 대체텍스트]`, `[표: 제목\n헤더 | 헤더\n행 | 값]`, `[[링크: 문구 | https://주소]]`.

# 여기담 클라이언트 장소(Place) 데이터 사용 조사

조사 방법은 로컬 클론 읽기만 사용했습니다. 브라우저나 `gh` 명령은 쓰지 않았고, 파일도 수정하지 않았습니다. 체크아웃도 바꾸지 않았고, `git show <브랜치>:<경로>` 로만 다른 브랜치의 파일 내용을 읽었습니다.

## 0. 조사 대상 브랜치

`git -C /Users/bean/Desktop/Repository/2026-Yeogidam branch -a` 로 확인한 결과, 로컬 체크아웃은 `chore/#74`(HEAD `bbd1f1f`)였습니다. 이 브랜치의 `Frontend` 디렉터리는 `origin/main`과 같은 지점이며, `git log --oneline -- Frontend`로 확인하면 마지막으로 반영된 프론트엔드 커밋이 `fb12975 release: v1.0.1 클라이언트 구현 (#87)`입니다.

원격 브랜치 중 프론트엔드가 가장 최근에 갱신된 곳은 `origin/fe-dev`(최신 커밋 `fc065c7 fix: 메인 화면 진입 시 위치 권한 요청 타이밍 조정 (#214)`)였습니다. `origin/fe-release/1.1.0`과 `origin/fe/v1.1.0`은 둘 다 `12b6cbf`로, `fe-dev`보다 오래됐습니다.

`git diff --stat HEAD origin/fe-dev -- Frontend/src` 로 비교하면 `Frontend/src` 아래 50개 파일, 5,272줄 추가에 1,423줄 삭제가 있었습니다. 특히 과제에서 예로 든 화면 중 "대기함/후보 목록"에 해당하는 `Frontend/src/pages/inBox/inBoxScreen.tsx`와 "공유 히스토리"에 해당하는 `Frontend/src/pages/history/HistoryScreen.tsx`는 `origin/fe-dev`에만 있고, 현재 체크아웃(`chore/#74`, `origin/main`과 동일)에는 없습니다. 그래서 이 보고서는 `origin/fe-dev` 기준으로 작성했고, 체크아웃된 브랜치와 내용이 다른 부분은 그때그때 표시했습니다. `entities/place/types.ts`와 `entities/place/api.ts`는 두 브랜치에서 완전히 동일했습니다(diff 없음).

아래 파일 경로는 모두 `/Users/bean/Desktop/Repository/2026-Yeogidam/` 기준 상대 경로이며, 괄호로 브랜치를 표시하지 않은 경우 두 브랜치에서 동일한 내용입니다.

---

## 1. 화면별 렌더링 필드 목록

### 1-1. 화면 구조 확인 근거

`git show origin/fe-dev:Frontend/App.tsx`로 확인한 화면 연결 관계입니다.

- `Frontend/App.tsx:650` `<SavedPlacesScreen onOpenDetail={place => openDetailFrom('saved', place)} .../>`
- `Frontend/App.tsx:664-665` `<InBoxScreen onOpenHistory={() => setIsHistoryVisible(true)} .../>`
- `Frontend/App.tsx:577` `return <HistoryScreen onBack={() => setIsHistoryVisible(false)} />;`
- `Frontend/App.tsx:682` `<PlaceDetailScreen .../>`
- `Frontend/src/types/navigation.ts:3` (fe-dev) `export type MainScreen = 'saved' | 'map' | 'my' | 'inBox';` (체크아웃 브랜치는 `'saved' | 'map' | 'my'`뿐이라 `inBox` 탭 자체가 없습니다.)
- `Frontend/src/types/navigation.ts:5` `export type DetailSource = 'saved' | 'map';` (두 브랜치 동일) 이 타입은 장소 상세 화면이 오직 보관함 목록과 지도에서만 열린다는 것을 의미합니다. 대기함이나 히스토리에서는 장소 상세로 이동하는 경로 자체가 타입에 없습니다.
- `Frontend/src/pages/history/HistoryScreen.tsx:245` 뒤로가기 버튼의 `accessibilityLabel`이 `"대기함으로 돌아가기"`로 적혀 있어, 히스토리 화면이 대기함(inBox) 탭 안에서 진입하는 하위 화면임을 코드에서도 확인할 수 있습니다.

이 근거로 화면을 다섯 가지로 나눴습니다. 보관함 목록, 지도 핀과 바텀시트, 장소 상세, 대기함(후보 목록), 공유 히스토리입니다.

### 1-2. 필드별 사용 화면 표

`빈 문자열/undefined 처리`는 2절에서 더 자세히 다룹니다. 표의 `공유 히스토리`, `대기함` 두 열은 `origin/fe-dev`에만 존재하는 화면이라 별도로 표시했습니다.

| 필드 | 보관함 목록<br>`SavedPlaceGrid.tsx` | 지도 핀<br>(네이티브 마커) | 지도 바텀시트<br>`PlaceResultSheet.tsx` | 장소 상세<br>`PlaceInfo.tsx`/`PlaceInformation.tsx` | 대기함(fe-dev만)<br>`inBoxScreen.tsx` | 공유 히스토리(fe-dev만)<br>`HistoryScreen.tsx` |
|---|---|---|---|---|---|---|
| `id` | 리스트 key로만 사용 | 마커 id로 전송 | 리스트 key, 상세 진입 키 | `getPlaceReels(place.id)` 호출 | 리스트 key(대기 항목 id) | 리스트 key(장소 id) |
| `name` | 렌더링함 | 마커 라벨로 전송 | 렌더링함(목록/상세) | 렌더링함(제목) | 렌더링함, null이면 `'알 수 없는 장소'` | 렌더링함 |
| `category` | 렌더링 안 함 | 전송 안 함 | 렌더링함(중간 분류만 추출) | 렌더링함(전체 문자열) | 렌더링함(두 번째 분류만 추출) | 렌더링 안 함 |
| 주소(도로명/지번) | `address`만 렌더링 | 전송 안 함 | `fullAddress \|\| address` 렌더링 | `fullAddress`="도로명", `address`="지번" 두 줄 모두 렌더링 | `sourceAddress ?? roadAddress ?? address` 앞 2단어만 렌더링 | `road_address ?? address`만 렌더링(`source_address` 미사용) |
| `latitude`/`longitude` | 사용 안 함 | 마커 좌표로 전송, 필수 | 지도 중심 이동·화면 필터링에 사용, 텍스트로는 표시 안 함 | 사용 안 함 | 사용 안 함(타입엔 있음) | 사용 안 함(타입엔 있음) |
| `placeUrl`/`kakaoPlaceUrl` | 사용 안 함 | 사용 안 함 | 렌더링함("카카오맵으로 바로가기" 버튼) | 렌더링함(같은 버튼) | 사용 안 함(타입엔 있음) | 사용 안 함(타입엔 있음, 링크 버튼 없음) |
| `telephone` | 타입에 없음 | 타입에 없음 | 타입에 없음(상세 재사용 시에만) | 렌더링함(단, 실제 API select에 없어 항상 없음) | 타입에 없음 | 타입에 없음 |
| `thumbnailUrl`/`thumbnail_url` | 렌더링함(`image`) | 사용 안 함 | 렌더링함(목록/상세) | 렌더링함(상세 히어로 이미지) | 렌더링함 | 렌더링함(장소 카드, 릴스 썸네일과는 별개) |
| `photoAttribution`/`photo_attribution` | 사용 안 함 | 사용 안 함 | 사용 안 함(타입엔 있음) | 사용 안 함(타입엔 있음) | 사용 안 함(타입엔 있음) | 사용 안 함(타입엔 있음) |
| `kakaoPlaceId` | 타입에 없음(`InfoPlace`에만 존재, select에 없음) | 타입에 없음 | 타입에 없음 | 타입에 없음 | 타입에 없음 | 타입에 없음 |
| `savedPlaceId` | 사용 안 함(렌더링 무관) | 삭제 시 사용 | 삭제 시 사용(`deleteSavedPlaces`) | 삭제 시 사용(`deleteSavedPlaces`) | 해당 없음(개념 다름) | 해당 없음 |
| 저장 시각(`createdAt`/`lastSavedAt`) | 화면에 텍스트로 표시 안 함(정렬에만 사용) | 사용 안 함 | 사용 안 함 | 사용 안 함 | 해당 없음(`reviewedAt`은 있으나 미표시) | 화면엔 reel `created_at`만 날짜로 포맷해 표시, place의 저장 시각과는 다른 값 |

`images`(복수형, `ImageSourcePropType[]`)와 `thumbnailSource`는 `origin/fe-dev` 전체 트리에서 `git grep`으로 확인한 결과 `pages/`, `components/` 어디에도 참조가 없어 표에서 뺐습니다. 두 필드 모두 타입 정의와 모킹 데이터에만 존재합니다.

### 1-3. 화면별 근거 코드

**보관함 목록** `Frontend/src/pages/saved-places/components/SavedPlaceGrid.tsx`(fe-dev)
- 60-64행: `{place.image ? <Image source={place.image} .../> : <View style={styles.imagePlaceholder} />}`
- 77행: `<Text style={styles.name}>{place.name}</Text>`
- 78행: `<Text style={styles.address}>{place.address}</Text>`
- category, telephone, latitude/longitude, placeUrl, photoAttribution은 이 파일에서 전혀 참조하지 않습니다.

**지도 핀(네이티브 마커)** `Frontend/src/pages/map/MapScreen.tsx`(fe-dev, 274-277행)
```
savedPlacesJson={JSON.stringify(
  markerPlaces.map(({ id, name, latitude, longitude }) => ({
    id, name, latitude, longitude,
  })),
)}
```
마커에 실제로 전달하는 필드는 `id`, `name`, `latitude`, `longitude` 네 개뿐입니다. `category`, `address` 등은 204행에서 검색 필터링(`[place.name, place.category, place.address, place.fullAddress]`)에만 쓰이고 마커에는 전달되지 않습니다. 참고로 `Frontend/src/pages/map/components/PlaceMarker.tsx`라는 컴포넌트가 있지만(`label`, `left`, `top`, `selected` props만 받음) `git grep -n "PlaceMarker" Frontend/src`로 확인한 결과 이 컴포넌트를 import하는 곳이 없어, 실제 지도 핀은 이 JS 컴포넌트가 아니라 네이티브 지도 컴포넌트(`spec/KakaoMapNativeComponent`)가 `savedPlacesJson`을 받아 자체적으로 그립니다.

**지도 바텀시트** `Frontend/src/pages/map/components/PlaceResultSheet.tsx`(fe-dev)
- 654-699행(장소 목록 카드): 662-675행 썸네일(placeholder View 포함), 658·680·690행 `name`, 677·684행 `getMiddleCategory(place.category)`(66-74행에 정의, `>`로 분리한 두 번째 항목이 없으면 첫 번째 항목을 씀), 693-695행 `place.fullAddress || place.address`.
- 566-616행(장소 선택 시 상세 뷰): `PlaceDetailContent`(569행)를 그대로 재사용하고, 602-604행에서 `selectedPlace.placeUrl`이 있을 때만 `PlaceMapButton`을 렌더링합니다.
- 483-511행: `selectedPlace.savedPlaceId`가 있을 때만 `deleteSavedPlaces([selectedPlace.savedPlaceId])`를 호출합니다(486행 가드).

**장소 상세** `Frontend/src/pages/place-detail/components/PlaceInfo.tsx`, `PlaceInformation.tsx`, `PlaceMapButton.tsx`(세 파일 모두 두 브랜치 동일)
- `PlaceInfo.tsx:23` `<Text style={styles.name}>{place.name}</Text>`
- `PlaceInfo.tsx:24-26` `{place.category ? <Text ...>{place.category}</Text> : null}`
- `PlaceInfo.tsx:34,38` `place.fullAddress`를 주소 줄과 복사 버튼 라벨에 사용
- `PlaceInfo.tsx:43` `<Image source={place.image} style={styles.image} />`(널 가드 없음, 2절 참고)
- `PlaceInformation.tsx:43-53` "도로명"이라는 라벨로 `place.fullAddress`(45행), "지번"이라는 라벨로 `place.address`(50행)를 각각 한 줄씩 렌더링
- `PlaceInformation.tsx:56-73` `place.telephone`이 있을 때만 전화 아이콘·번호·복사 버튼 렌더링
- `PlaceMapButton.tsx:8-19` `Linking.openURL(url)`, 라벨 "카카오맵으로 바로가기"
- 상세 화면 진입점: `Frontend/src/pages/place-detail/PlaceDetailScreen.tsx:129`(fe-dev) `{place.placeUrl ? <PlaceMapButton url={place.placeUrl} /> : null}`

**대기함(후보 목록)** `Frontend/src/pages/inBox/inBoxScreen.tsx`(fe-dev 전용, 체크아웃 브랜치엔 이 파일도 화면도 없음)
- 43-51행:
```
function placeAddress(place: InboxPlace) {
  const address =
    place.place?.sourceAddress ??
    place.place?.roadAddress ??
    place.place?.address ??
    '';
  return address.split(/\s+/).filter(Boolean).slice(0, 2).join(' ');
}
```
- 53-58행: `secondaryCategory`는 `category.split('>')`의 두 번째 항목만 반환(첫 번째로 대체하지 않음, `PlaceResultSheet`의 `getMiddleCategory`와 다름)
- 418-430행: `place.place?.thumbnailUrl`이 있으면 `<Image>`, 없으면 `<View style={[styles.placeImage, styles.imagePlaceholder]} />`
- 433행: `{place.place?.name ?? '알 수 없는 장소'}`
- 440-442행: `{placeAddress(place)}`
- `git grep -n "PlaceDetail\|kakaoPlaceUrl\|photoAttribution\|latitude\|longitude" Frontend/src/pages/inBox/inBoxScreen.tsx`로 확인한 결과 이 화면은 장소 상세로 이동하는 코드도, `kakaoPlaceUrl`·`photoAttribution`·좌표를 쓰는 코드도 전혀 없습니다.

**공유 히스토리** `Frontend/src/pages/history/HistoryScreen.tsx`(fe-dev 전용, 체크아웃 브랜치엔 이 파일도 화면도 없음)
- 목록 항목(`HistoryItem`, 80-195행)은 reel 정보(`instagram_thumbnail_url`, 제목, 처리 상태)만 쓰고 장소 필드는 전혀 쓰지 않습니다.
- 장소 필드는 개별 reel을 눌러 들어간 상세(`HistorySuccessDetail`, 226-318행)에서만 나타납니다.
```
298	            places.map(place => (
299	              <View key={place.id} style={styles.placeCard}>
300	                <Image
301	                  source={{ uri: place.thumbnail_url ?? placeThumbnail }}
302	                  style={styles.placeImage}
303	                />
304	                <Text numberOfLines={1} style={styles.placeName}>
305	                  {place.name}
306	                </Text>
307	                <Text numberOfLines={1} style={styles.placeAddress}>
308	                  {place.road_address ?? place.address ?? ''}
309	                </Text>
310	              </View>
311	            ))
```
- `category`, `latitude`/`longitude`, `kakao_place_url`, `photo_attribution`은 `HistoryPlace` 타입엔 있지만 이 파일 어디에서도 읽지 않습니다(`git grep`으로 확인, 3-4절 참고).

---

## 2. 필드가 비어 있을 때(null) 화면 동작

| 필드 | 비어 있을 때 동작 | 근거 |
|---|---|---|
| `name` | 값이 원래 없는 경우는 `Place`/`HistoryPlace` 타입상 없지만, `InboxPlace.place` 객체 자체가 null이면 `'알 수 없는 장소'`라는 고정 문구로 대체됩니다. 그 외 화면은 널 체크 없이 그대로 렌더링하므로, 빈 문자열이 들어오면 빈 문자열이 그대로 보입니다. | `inBoxScreen.tsx:433,446` / `SavedPlaceGrid.tsx:77` 등 |
| `category` | 모든 렌더링 지점에서 값이 없으면(빈 문자열, null, undefined) 카테고리 줄·배지 자체를 그리지 않습니다. 항목이 숨겨지는 방식입니다. | `PlaceInfo.tsx:24-26`, `PlaceResultSheet.tsx:677-687`, `inBoxScreen.tsx:435-439` |
| 주소(`address`/`fullAddress`) | `entities/place/api.ts:8`에서 `sourceAddress ?? roadAddress ?? address ?? ''`로 계산해 항상 문자열(최악의 경우 빈 문자열)을 만들어 둡니다. 그래서 주소를 렌더링하는 `Text`는 숨겨지지 않고 항상 그려지며, 값이 없으면 빈 줄만 남습니다. `PlaceInformation.tsx`의 "도로명"/"지번" 두 줄도 라벨과 복사 버튼은 항상 뜨고, 복사할 값만 빈 문자열이 됩니다. | `entities/place/api.ts:8,15-16`, `PlaceInformation.tsx:43-53` |
| `latitude`/`longitude` | `entities/place/api.ts:17-18`에서 null이면 `undefined`로 바뀝니다. `MapScreen.tsx`는 좌표가 `undefined`인 장소를 `placesWithCoordinates` 계산에서 걸러내므로(151행 부근), 좌표 없는 장소는 지도에서 핀도, 바텀시트 "현재 지도 영역" 목록도 전혀 나타나지 않습니다. 다만 보관함 목록에는 좌표 필터가 없어 그대로 나타납니다. | `entities/place/api.ts:17-18`, `MapScreen.tsx:151` 부근 |
| `placeUrl`(`kakaoPlaceUrl`) | 값이 없으면 "카카오맵으로 바로가기" 버튼 자체가 렌더링되지 않습니다(비활성 상태로 보여주는 것이 아니라 완전히 사라집니다). | `PlaceDetailScreen.tsx:129`, `PlaceResultSheet.tsx:602-604` |
| `telephone` | 값이 없으면 전화 아이콘·번호·복사 버튼 한 묶음이 통째로 렌더링되지 않습니다. 다만 `SAVED_PLACES_SELECT`(`entities/info/api.ts:14-20`), `INBOX_REELS_SELECT`(`entities/content/inbox-api.ts:5-10`), `HISTORY_DETAIL_SELECT`(`entities/content/api.ts:18`) 어디에도 `telephone` 컬럼이 없어서, 실제 API 경로로 들어온 장소는 시드 데이터에 전화번호가 있어도 클라이언트까지 전달되지 않습니다. 이 UI는 현재 코드 경로상 항상 비어 있는 상태로만 도달합니다. | `PlaceInformation.tsx:56-73`, 위 세 SELECT 문자열 |
| 썸네일(`thumbnailUrl`/`thumbnail_url`) | 화면마다 다릅니다. (1) `SavedPlaceGrid.tsx`/`PlaceResultSheet.tsx` 목록 카드는 단색 `View`(`styles.imagePlaceholder`, 연보라색 `#d8dffe`)로 대체합니다. (2) `PlaceInfo.tsx:43`(장소 상세 히어로 이미지)은 널 가드가 전혀 없이 `<Image source={place.image} />`를 그대로 렌더링합니다. `place.image`가 `undefined`면 빈 투명 이미지 영역만 남고 별도 placeholder 색상이나 이미지가 뜨지 않습니다. (3) `inBoxScreen.tsx:423-429`는 (1)과 같은 단색 View 방식입니다. (4) `HistoryScreen.tsx:301`은 `place.thumbnail_url ?? placeThumbnail`로, 로컬 이미지가 아니라 `https://www.figma.com/api/mcp/asset/9313bcb8-b3f7-43b7-847e-e794cf94e2d9.png`라는 피그마 MCP 원격 URL로 대체합니다(38-39행에 상수로 선언). 같은 파일의 reel 썸네일 placeholder(`thumbnail` 상수, 34행)도 별도의 피그마 MCP URL입니다. | 각 파일 줄 번호 위에 표기 |
| `photoAttribution`/`photo_attribution` | 렌더링하는 코드 자체가 없어서 null이든 값이 있든 화면에 아무 영향이 없습니다. 3절 참고. | 3절 |
| `kakaoPlaceId` | `InfoPlace`(`entities/info/types.ts:76`) 타입에는 있지만, 실제로 쓰는 select 문자열(`SAVED_PLACES_SELECT`, `INBOX_REELS_SELECT`, `HISTORY_SELECT`, `HISTORY_DETAIL_SELECT`) 어디에도 포함돼 있지 않고, `Place`/`InboxPlace`/`HistoryPlace` 어느 화면용 타입에도 없습니다. 값이 있어도 클라이언트까지 오지 않습니다. | `entities/info/types.ts:76`, 각 SELECT 문자열 |
| `images`(복수형) | `Place.images`는 어떤 생산자 코드에서도 채워지지 않고(항상 `undefined`), 현재 `origin/fe-dev`의 어떤 화면도 읽지 않습니다. 완전히 쓰이지 않는 필드입니다. 체크아웃된 브랜치(`main`/v1.0.1)의 구버전 `PlaceResultSheet.tsx`는 `place.images ?? [place.image, place.image, place.image, place.image]`로 4장짜리 사진 스트립의 fallback을 만들었지만(구버전 459-464행), 이 로직 자체가 `origin/fe-dev`에서는 삭제됐습니다. | 구버전 `PlaceResultSheet.tsx:459-464`(체크아웃 브랜치), fe-dev는 해당 없음 |
| 저장 시각(`createdAt`/`lastSavedAt`) | 정렬 조건(`entities/info/api.ts:452` `order=last_saved_at.desc,id.desc`)과 `MapScreen.tsx`의 중복 제거 Map 키로만 쓰이고, 날짜·시간 텍스트로 화면에 표시하는 코드는 `pages/`, `components/` 어디에도 없습니다. `HistoryScreen.tsx`가 표시하는 날짜(`formatHistoryDate`, 197-207행)는 reel의 `created_at`이라 장소 저장 시각과는 다른 값입니다. | `entities/info/api.ts:452`, `HistoryScreen.tsx:197-207` |

---

## 3. 썸네일 저작자 표시(photo_attribution) 렌더링 여부

렌더링하는 코드가 없습니다. `origin/fe-dev` 전체 `Frontend/src`에 대해 `git grep -n "photoAttribution\|photo_attribution" origin/fe-dev -- Frontend/src`로 확인한 결과, 다음 파일에서만 나타납니다.

- `Frontend/src/entities/info/types.ts:88,160`(타입 정의, `Pick` 목록)
- `Frontend/src/entities/info/api.ts:19,410,434`(select 문자열, 응답 타입, 매핑 함수)
- `Frontend/src/entities/info/mocks.ts:39,57`(모킹 데이터, 값은 각각 `'Kakao Place'`, `'@seoul_sources'`)
- `Frontend/src/entities/content/types.ts:49`(`HistoryPlace` 타입)
- `Frontend/src/entities/content/api.ts:18`(`HISTORY_DETAIL_SELECT` 문자열)
- `Frontend/src/entities/content/inbox-api.ts:9,28,60,99`(select 문자열, 응답 타입, 매핑 함수)

`Frontend/src/pages`와 `Frontend/src/components` 아래에서는 같은 명령으로 단 한 건도 나오지 않았습니다. 즉 이 필드는 API 파싱 계층까지만 전달되고, 화면을 구성하는 컴포넌트(장소 상세, 보관함 목록, 지도, 대기함, 히스토리 어디에도)에는 전달되지 않습니다. `Place`(`entities/place/types.ts`), `InboxPlace.place`(`inbox-api.ts:49-61`), `HistoryPlace`(`content/types.ts:38-50`) 세 화면용 타입 중 `Place`에는 애초에 이 필드 자체가 없고, `InboxPlace`와 `HistoryPlace`에는 필드는 있지만 해당 화면 컴포넌트가 읽지 않습니다.

HTML 링크 형태로 렌더링하는지도 확인 대상이었는데, 렌더링 코드가 없으므로 해당 사항이 없습니다. 참고로 React Native는 `dangerouslySetInnerHTML` 같은 HTML 삽입 수단이 없어서, 설령 이 필드를 나중에 쓰더라도 원문 그대로의 HTML 링크로 렌더링하려면 별도의 파서나 `Linking.openURL`을 쓰는 커스텀 컴포넌트가 필요합니다. 모킹 데이터의 값(`'Kakao Place'`, `'@seoul_sources'`)은 URL이 아니라 짧은 출처 텍스트 형태였지만, 실제 백엔드/DB에 저장되는 값의 형식은 클라이언트 코드만으로는 확인 못 했습니다.

---

## 4. 카카오 장소 URL 이동 링크

있습니다. `git grep -n "kakaoPlaceUrl\|kakao_place_url\|placeUrl" origin/fe-dev -- Frontend/src`로 전체를 확인한 결과, 실제로 링크를 그리는 곳은 두 군데뿐입니다.

- `Frontend/src/pages/place-detail/PlaceDetailScreen.tsx:129` `{place.placeUrl ? <PlaceMapButton url={place.placeUrl} /> : null}`
- `Frontend/src/pages/map/components/PlaceResultSheet.tsx:602-604` `{selectedPlace.placeUrl ? <PlaceMapButton url={selectedPlace.placeUrl} /> : null}`

두 곳 모두 같은 컴포넌트 `Frontend/src/pages/place-detail/components/PlaceMapButton.tsx`(두 브랜치 동일)를 사용합니다.

```
8  export function PlaceMapButton({ url }: PlaceMapButtonProps) {
9    return (
10     <Pressable
11       onPress={() => Linking.openURL(url)}
12       style={({ pressed }) => [styles.button, pressed && styles.pressed]}
13       accessibilityRole="link"
14       accessibilityLabel="카카오맵으로 바로가기"
15     >
16       <Text style={styles.icon}>➤</Text>
17       <Text style={styles.label}>카카오맵으로 바로가기</Text>
```

쓰는 필드는 `place.placeUrl`이며, 이 값은 `entities/place/api.ts:19`에서 `placeUrl: place.kakaoPlaceUrl ?? undefined`로 채워집니다. 즉 최종적으로는 Supabase 응답의 `kakao_place_url` 컬럼(`entities/info/api.ts:432` `kakaoPlaceUrl: item.place.kakao_place_url`)입니다. 대기함(`inBoxScreen.tsx`)과 공유 히스토리(`HistoryScreen.tsx`)는 `kakaoPlaceUrl`/`kakao_place_url`을 select 문자열에 포함하고 타입에도 갖고 있지만, 두 화면 모두 이 값을 읽거나 버튼을 그리는 코드가 없습니다.

---

## 5. 타입 정의와 API 응답 파싱 코드의 전체 필드 목록

### 5-1. `Place`(화면 공통 표시 모델) `Frontend/src/entities/place/types.ts:3-17`(두 브랜치 동일, 주석 없음)

```ts
export type Place = {
  id: string;
  savedPlaceId?: string;
  kakaoPlaceId?: string;
  name: string;
  category?: string;
  address: string;
  fullAddress: string;
  latitude?: number;
  longitude?: number;
  placeUrl?: string;
  telephone?: string;
  image?: ImageSourcePropType;
  images?: ImageSourcePropType[];
};
```

이 타입을 만드는 함수는 `Frontend/src/entities/place/api.ts:4-22`(두 브랜치 동일)입니다.

```ts
/** 저장 장소 조인 응답을 저장 목록과 지도에서 공통으로 쓰는 표시 모델로 변환합니다. */
export function toSavedPlaceDisplayPlace(savedPlace: SavedPlaceListItem): Place {
  const {place} = savedPlace;
  const imageUrl = savedPlace.thumbnailUrl ?? place.thumbnailUrl;
  const address = place.sourceAddress ?? place.roadAddress ?? place.address ?? '';

  return {
    id: place.id,
    savedPlaceId: savedPlace.id,
    name: place.name,
    category: place.category ?? undefined,
    address,
    fullAddress: address,
    latitude: place.latitude ?? undefined,
    longitude: place.longitude ?? undefined,
    placeUrl: place.kakaoPlaceUrl ?? undefined,
    image: imageUrl ? {uri: imageUrl} : undefined,
  };
}
```

여기서 확인할 점이 있습니다. 8행과 15-16행을 보면 `address`와 `fullAddress`가 완전히 같은 값(`sourceAddress ?? roadAddress ?? address ?? ''`)으로 채워집니다. 그런데 `PlaceInformation.tsx:43-53`은 `fullAddress`를 "도로명" 라벨로, `address`를 "지번" 라벨로 서로 다른 두 줄에 나눠 그립니다. 즉 현재 구현에서는 이 두 줄의 텍스트가 항상 같은 문자열이 됩니다. `telephone`과 `kakaoPlaceId`는 이 함수가 아예 채우지 않으므로 `Place`에 담겨 화면까지 오는 값은 항상 `undefined`입니다. `images`(복수형)도 이 함수에서 채우지 않습니다.

### 5-2. `InfoPlace`, `SavedPlaceInfo`, `SavedPlaceListItem` `Frontend/src/entities/info/types.ts`(fe-dev, 74-176행)

```ts
export type InfoPlace = {
  id: string;
  kakaoPlaceId?: string | null;
  googlePlaceId?: string | null;
  name: string;
  category?: string | null;
  roadAddress?: string | null;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  kakaoPlaceUrl?: string | null;
  telephone?: string | null;
  thumbnailUrl?: string | null;
  thumbnailSource?: ThumbnailSource | null;
  photoAttribution?: string | null;
  sourceAddress?: string | null;
  createdAt: string;
};
```

```ts
export type SavedPlaceInfo = {
  id: string;
  userId: string;
  placeId: string;
  thumbnailUrl?: string | null;
  createdAt: string;
  lastSavedAt?: string;
};

/** `saved_places`와 `places` 조인 조회에 사용하는 목록 항목입니다. */
export type SavedPlaceListItem = Pick<
  SavedPlaceInfo,
  'id' | 'thumbnailUrl' | 'createdAt' | 'lastSavedAt'
> & {
  place: Pick<
    InfoPlace,
    | 'id'
    | 'name'
    | 'category'
    | 'sourceAddress'
    | 'roadAddress'
    | 'address'
    | 'latitude'
    | 'longitude'
    | 'kakaoPlaceUrl'
    | 'thumbnailUrl'
    | 'photoAttribution'
  >;
};
```

`SavedPlaceListItem.place`가 실제로 화면까지 오는 장소 필드의 전체 목록입니다. `InfoPlace`에 있는 `kakaoPlaceId`, `googlePlaceId`, `roadAddress`, `telephone`, `thumbnailSource`는 이 `Pick` 목록에서 빠져 있어 `SavedPlaceListItem`으로는 전달되지 않습니다(체크아웃 브랜치도 `lastSavedAt`만 빼면 동일).

이 타입을 채우는 실제 REST 호출은 `Frontend/src/entities/info/api.ts`(fe-dev)에 있습니다.

```ts
// 14-20행
const SAVED_PLACES_SELECT = [
  'id',
  'thumbnail_url',
  'created_at',
  'last_saved_at',
  'place:places(id,name,category,source_address,road_address,address,latitude,longitude,kakao_place_url,thumbnail_url,photo_attribution)',
].join(',');
```

```ts
// 394-412행
type SupabaseSavedPlaceResponse = {
  id: string;
  thumbnail_url: string | null;
  created_at: string;
  last_saved_at: string;
  place: {
    id: string;
    name: string;
    category: string | null;
    source_address: string | null;
    road_address: string | null;
    address: string | null;
    latitude: number | null;
    longitude: number | null;
    kakao_place_url: string | null;
    thumbnail_url: string | null;
    photo_attribution: string | null;
  };
};

/** Supabase 전용 JSON을 앱의 `SavedPlaceListItem` 계약으로 바꿉니다. */
function toSavedPlaceListItem(
  item: SupabaseSavedPlaceResponse,
): SavedPlaceListItem {
  return {
    id: item.id,
    thumbnailUrl: item.thumbnail_url,
    createdAt: item.created_at,
    lastSavedAt: item.last_saved_at,
    place: {
      id: item.place.id,
      name: item.place.name,
      category: item.place.category,
      sourceAddress: item.place.source_address,
      roadAddress: item.place.road_address,
      address: item.place.address,
      latitude: item.place.latitude,
      longitude: item.place.longitude,
      kakaoPlaceUrl: item.place.kakao_place_url,
      thumbnailUrl: item.place.thumbnail_url,
      photoAttribution: item.place.photo_attribution,
    },
  };
}
```

체크아웃 브랜치(`chore/#74`/`main`)의 같은 SELECT는 `last_saved_at`이 없고 정렬도 `order=created_at.desc`였습니다(`entities/info/api.ts:14-19,448` 구버전). `deleteSavedPlaces`(신규, fe-dev 495-598행)는 이 select와 무관하게 `saved_places` 테이블에 `DELETE` 요청만 보내고 장소 필드를 다루지 않습니다.

### 5-3. `HistoryPlace` 계열 `Frontend/src/entities/content/types.ts:23-61`(fe-dev 전용)

```ts
export type HistoryReel = {
  id: string;
  instagram_url: string | null;
  instagram_title: string | null;
  instagram_description: string | null;
  instagram_author_username: string | null;
  instagram_thumbnail_url: string | null;
  processing_status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  failure_reason: string | null;
  save_mode: string | null;
  created_at: string;
};

export type HistoryCursor = Pick<HistoryReel, 'created_at' | 'id'>;

export type HistoryPlace = {
  id: string;
  name: string;
  category: string | null;
  source_address: string | null;
  road_address: string | null;
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  kakao_place_url: string | null;
  thumbnail_url: string | null;
  photo_attribution: string | null;
};

export type HistoryReelPlace = {
  id: string;
  position: number;
  place: HistoryPlace | null;
};

export type HistoryReelDetail = HistoryReel & {
  extraction: {
    extraction_places: HistoryReelPlace[];
  } | null;
};
```

이 타입은 snake_case 그대로이고(다른 곳과 달리 camelCase로 변환하는 매핑 함수가 없습니다), `telephone`과 `kakaoPlaceId`에 해당하는 컬럼이 원래부터 없습니다. select 문자열은 `Frontend/src/entities/content/api.ts:16-18`(fe-dev)입니다.

```ts
const HISTORY_SELECT =
  'id,instagram_url,instagram_title,instagram_description,instagram_author_username,instagram_thumbnail_url,processing_status,failure_reason,save_mode,created_at';
const HISTORY_DETAIL_SELECT = `${HISTORY_SELECT},extraction:reel_extractions!reels_extraction_id_fkey(extraction_places:reel_extraction_places(id,position,place:places(id,name,category,source_address,road_address,address,latitude,longitude,kakao_place_url,thumbnail_url,photo_attribution)))`;
```

목록 조회(`HISTORY_SELECT`, `getHistoryReels`, `api.ts:52-92`)에는 장소 필드가 전혀 없고, reel 하나를 열었을 때만(`HISTORY_DETAIL_SELECT`, `getHistoryReelDetail`, `api.ts:20-42`) 장소 배열을 함께 받아옵니다.

### 5-4. `InboxPlace`/`InboxReel` `Frontend/src/entities/content/inbox-api.ts`(fe-dev 전용, 전체가 신규 파일)

```ts
// 5-10행
const INBOX_REELS_SELECT = [
  'id',
  'created_at',
  'extraction:reel_extractions(instagram_title,instagram_description,instagram_author_username,instagram_thumbnail_url)',
  'queue_items:reel_queue_items!inner(id,position,review_status,reviewed_at,place:places(id,name,category,source_address,road_address,address,latitude,longitude,kakao_place_url,thumbnail_url,photo_attribution))',
].join(',');
```

```ts
// 44-71행
export type InboxPlace = {
  id: string;
  position: number;
  reviewStatus: string;
  reviewedAt: string | null;
  place: {
    id: string;
    name: string;
    category: string | null;
    sourceAddress: string | null;
    roadAddress: string | null;
    address: string | null;
    latitude: number | null;
    longitude: number | null;
    kakaoPlaceUrl: string | null;
    thumbnailUrl: string | null;
    photoAttribution: string | null;
  } | null;
};

export type InboxReel = {
  id: string;
  instagramTitle: string | null;
  instagramDescription: string | null;
  instagramAuthorUsername: string | null;
  instagramThumbnailUrl: string | null;
  places: InboxPlace[];
};
```

`InboxPlace.id`는 장소 id가 아니라 대기 항목(`reel_queue_items`)의 id이고, 실제 장소 필드는 `InboxPlace.place`(null 가능) 안에 들어 있습니다. `resolveQueueItems`(`inbox-api.ts:255-324`)로 저장/폐기 처리를 할 때도 이 대기 항목 id를 씁니다.

### 5-5. `SaveInstagramReelResponse`(콘텐츠 저장 응답) `Frontend/src/entities/content/types.ts:5-13`(fe-dev, 주석 없음)

```ts
export type SaveInstagramReelResponse = {
  reelId: string;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  saveMode: 'REVIEW_QUEUE' | 'AUTO_SAVE';
  placeId?: string;
  placeIds?: string[];
  failureReason?: string;
  reused: boolean;
};
```

체크아웃 브랜치에는 `saveMode` 필드가 없습니다. 이 응답 자체엔 장소 상세 필드(이름, 주소 등)가 없고 id만 있어서, 저장 직후 화면은 이 응답만으로는 장소 이름이나 주소를 보여줄 수 없고 뒤이어 대기함/보관함 목록을 다시 불러와야 합니다.

---

## 참고: 확인 못 한 부분

- `places` 테이블의 실제 컬럼 목록과 `photo_attribution`에 실제로 들어가는 값의 형식(순수 텍스트인지 URL/HTML 포함 텍스트인지)은 클라이언트 코드만으로는 확인 못 했습니다. 모킹 데이터(`entities/info/mocks.ts:39,57`)의 값만 참고용으로 확인했습니다.
- `origin/fe-release/1.1.0`(`origin/fe/v1.1.0`과 동일 커밋)의 정확한 화면 상태는 별도로 조사하지 않았습니다. `origin/fe-dev`가 이보다 한 커밋 더 앞서 있다는 것만 커밋 로그로 확인했습니다.
- 네이티브 쪽(`android/`, `ios/`, `spec/KakaoMapNativeComponent`)이 `savedPlacesJson`을 받은 뒤 마커를 실제로 어떻게 그리는지(아이콘, 라벨 스타일 등)는 TypeScript/JavaScript 범위 밖이라 조사하지 않았습니다.

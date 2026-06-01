# 바탕화면 카드형 캘린더

바탕화면에 항상 띄워두는 가벼운 캘린더 위젯입니다.

## 기능
- 📅 한 달씩 보여주는 카드형 달력 (`‹` `›` 로 월 이동, `오늘로` 버튼)
- 🇰🇷 한국 공휴일 자동 표시 (오프라인, `holidays` 라이브러리)
  - 빨강 = 일요일·공휴일 / 파랑 = 토요일 / 파란 동그라미 = 오늘
- 📝 날짜 클릭 → 그 날의 일정 메모 저장 (메모 있는 날은 주황 점 표시)
- 📌 핀 버튼: 항상 위에 고정 on/off
- 🖱️ 창을 드래그해서 원하는 위치로 이동 (위치 자동 저장)

## 처음 설치 (Windows)
1. **Python 3.10 이상** 설치 ([python.org](https://www.python.org/downloads/), 설치 시 *Add Python to PATH* 체크)
2. 이 저장소를 받기
   ```powershell
   git clone <저장소 주소>
   cd desktop_calendar
   ```
3. 필요한 라이브러리 설치
   ```powershell
   pip install -r requirements.txt
   ```

## 실행
- **`캘린더_실행.vbs`** 더블클릭 → 콘솔 창 없이 캘린더만 뜸
- 또는 터미널에서 `python calendar_app.py` (에러 메시지를 보고 싶을 때)

> 처음 실행하면 `events.json`(일정 메모)·`config.json`(창 위치·투명도)이 자동으로 만들어집니다.

## 부팅 시 자동 실행 (선택)
1. `Win+R` → `shell:startup` 입력 → 시작프로그램 폴더가 열림
2. `캘린더_실행.vbs`를 **마우스 우클릭 → 바로 가기 만들기**
3. 만들어진 바로 가기를 시작프로그램 폴더로 옮기기

## 파일 설명
| 파일 | 설명 |
|------|------|
| `calendar_app.py` | 메인 프로그램 |
| `캘린더_실행.vbs` | 콘솔 없이 실행하는 런처 |
| `requirements.txt` | 필요한 라이브러리 목록 |
| `events.json` | 저장된 일정 메모 (자동 생성, git 제외) |
| `config.json` | 창 위치·핀 상태 (자동 생성, git 제외) |

## 자동 실행 끄고 싶을 때
시작 → 실행(Win+R) → `shell:startup` 입력 →
열린 폴더에서 **`바탕화면 캘린더.lnk`** 삭제

## 종료
캘린더 우측 상단의 **`✕`** 버튼 클릭

## 필요 라이브러리
- `PySide6` — GUI
- `holidays` — 한국 공휴일 (오프라인)

```
pip install -r requirements.txt
```

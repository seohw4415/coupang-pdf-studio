# 쿠팡 PDF 통합 도우미

Windows 10/11 64비트용 라벨·명세서 정리 및 납품정보 엑셀 추출 프로그램입니다. 업무 PDF/엑셀은 PC에서만 처리하며 업로드하지 않습니다.

## 설치와 업데이트

Releases의 CoupangPDF_Setup 설치파일을 최초 한 번 실행합니다. 이후 오른쪽 아래 업데이트 확인 버튼으로 새 버전을 확인하고 적용합니다. 실행 시 새 버전도 자동 확인합니다. PDF 처리 중이거나 대기 파일이 있으면 업데이트를 시작하지 않습니다.

HTTPS 공식 주소, 크기 및 SHA256을 확인한 패키지를 versions 폴더에 준비하고, 재실행 후 Qt 화면 준비 신호가 도착한 뒤 활성 버전을 변경합니다. 시작 실패 시 기존 버전으로 복구합니다. 별도 코드 서명 인증서는 없으며 GitHub 배포 저장소가 신뢰 경계입니다.

## 다음 버전 개발

app/version.json 및 app/update_core.py VERSION을 함께 증가시키고 source/installer.nsi 버전도 갱신하세요. main에 소스를 반영하면 Windows 빌드, 13개 안전성 테스트, 실제 Windows 설치/화면 시작/패키지 적용/재실행 테스트 후 Release를 발행합니다. 기존 공개 버전은 덮어쓰지 않습니다. 검증한 공개 다운로드 파일의 해시가 일치한 뒤 마지막으로 update.json을 갱신합니다.

GitHub Actions 작업이 성공했는지 확인한 후 사용자에게 배포 완료를 안내하세요. Windows CI 테스트가 모든 업무 PDF 및 사용자 PC 환경의 검증을 대신하지는 않습니다.

## 구성

app/desktop.py: 안정적인 실행 감독. app/main.py: Qt 진입점. app/update_core.py: 다운로드 검증과 준비. app/update_ui.py: 업데이트 UI. source/build_windows.py: Python 3.12.10 및 고정된 패키지 버전으로 독립 실행 번들 생성.

초기 실행 감독과 runtime은 남고 각 업데이트에는 자체 runtime이 포함됩니다. 감독 프로그램 자체 변경은 별도 호환성 검토가 필요합니다.

기존 앱 표기에 따라 애플리케이션 코드는 AGPL-3.0-or-later. 각 포함 라이브러리 라이선스는 배포 runtime에 유지됩니다.

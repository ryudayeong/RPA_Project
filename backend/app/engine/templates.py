"""
워크플로우 프리셋 템플릿 — 엔터프라이즈 시나리오

각 템플릿은 WorkflowBuilder의 plan 형식과 동일하며,
프론트엔드에서 선택하면 즉시 워크플로우로 변환 가능.
"""

from typing import List, Dict, Any


TEMPLATES: List[Dict[str, Any]] = [
    # ── 1. 경쟁사 가격 모니터링 ──
    {
        "id": "price_monitoring",
        "category": "비즈니스 인텔리전스",
        "name": "경쟁사 가격 모니터링",
        "description": "주요 이커머스에서 지정 상품의 가격을 수집하여 엑셀로 비교 리포트 생성",
        "difficulty": "intermediate",
        "estimated_time": "2-5분",
        "tags": ["가격비교", "이커머스", "경쟁분석"],
        "variables": {
            "search_query": "무선 이어폰",
            "output_file": "price_comparison.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "쿠팡 검색", "params": {"url": "https://www.coupang.com/np/search?component=&q={{search_query}}&channel=user"}},
            {"type": "wait", "label": "페이지 로드 대기", "params": {"ms": 7000}},
            {"type": "text_extract", "label": "쿠팡 상품명 추출", "params": {"selector": "[class*=\"productName\"]", "variable_name": "coupang_names", "all": "true"}},
            {"type": "text_extract", "label": "쿠팡 가격 추출", "params": {"selector": "[class*=\"priceValue\"]", "variable_name": "coupang_prices", "all": "true"}},
            {"type": "screenshot", "label": "쿠팡 스크린샷", "params": {"fileName": "coupang_result.png"}},
            {"type": "excel_write", "label": "쿠팡 상품명 저장", "params": {"filePath": "{{output_file}}", "data": "{{coupang_names}}", "sheet": "쿠팡_상품명"}},
            {"type": "excel_write", "label": "쿠팡 가격 저장", "params": {"filePath": "{{output_file}}", "data": "{{coupang_prices}}", "sheet": "쿠팡_가격"}},
            {"type": "log", "label": "완료", "params": {"message": "가격 모니터링 완료: {{search_query}}", "level": "info"}},
        ],
    },

    # ── 2. 뉴스 모니터링 및 클리핑 ──
    {
        "id": "news_clipping",
        "category": "미디어 모니터링",
        "name": "뉴스 모니터링 리포트",
        "description": "네이버 뉴스에서 키워드 관련 최신 기사를 수집하여 리포트 생성",
        "difficulty": "beginner",
        "estimated_time": "1-3분",
        "tags": ["뉴스", "미디어", "리포트"],
        "variables": {
            "search_keyword": "인공지능",
            "output_file": "news_report.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "네이버 뉴스 검색", "params": {"url": "https://search.naver.com/search.naver?where=news&query={{search_keyword}}"}},
            {"type": "wait", "label": "검색 결과 대기", "params": {"ms": 5000}},
            {"type": "js_execute", "label": "기사 제목 추출 (JS)", "params": {
                "script": "(() => { const links = document.querySelectorAll('a[href]'); const seen = new Set(); const titles = []; for (const a of links) { const href = a.href || ''; const text = a.textContent.trim(); if (text.length < 10 || text.length > 200) continue; if (seen.has(href)) continue; if (/static|promotion|channelPromo/.test(href)) continue; if (!/article|newsView|articleView/.test(href)) continue; const p = a.parentElement ? a.parentElement.textContent.trim() : ''; if (p.length > text.length * 3) continue; seen.add(href); titles.push(text); } return JSON.stringify(titles.slice(0, 10)); })()",
                "variable_name": "news_titles",
            }},
            {"type": "screenshot", "label": "뉴스 결과 스크린샷", "params": {"fileName": "news_result.png"}},
            {"type": "excel_write", "label": "뉴스 엑셀 저장", "params": {"filePath": "{{output_file}}", "data": "{{news_titles}}", "sheet": "뉴스목록"}},
            {"type": "log", "label": "완료", "params": {"message": "뉴스 모니터링 완료: {{search_keyword}}", "level": "info"}},
        ],
    },

    # ── 3. 구글 검색 결과 수집 ──
    {
        "id": "google_search_scrape",
        "category": "데이터 수집",
        "name": "구글 검색 결과 수집",
        "description": "구글에서 키워드를 검색하고 결과 제목을 엑셀로 저장",
        "difficulty": "beginner",
        "estimated_time": "1-2분",
        "tags": ["구글", "검색", "데이터수집"],
        "variables": {
            "search_query": "Python RPA 자동화",
            "output_file": "google_results.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "구글 검색", "params": {"url": "https://www.google.com/search?q={{search_query}}"}},
            {"type": "wait", "label": "검색 결과 대기", "params": {"ms": 5000}},
            {"type": "text_extract", "label": "검색 결과 제목 추출", "params": {"selector": "h3", "variable_name": "google_titles", "all": "true"}},
            {"type": "screenshot", "label": "검색 결과 스크린샷", "params": {"fileName": "google_search.png"}},
            {"type": "excel_write", "label": "엑셀 저장", "params": {"filePath": "{{output_file}}", "data": "{{google_titles}}", "sheet": "검색결과"}},
            {"type": "log", "label": "완료", "params": {"message": "구글 검색 수집 완료", "level": "info"}},
        ],
    },

    # ── 4. 웹 페이지 상태 모니터링 ──
    {
        "id": "website_monitoring",
        "category": "인프라 모니터링",
        "name": "웹사이트 상태 점검",
        "description": "지정된 웹사이트 목록의 가용성과 응답 시간을 확인하여 리포트 생성",
        "difficulty": "intermediate",
        "estimated_time": "3-5분",
        "tags": ["모니터링", "인프라", "가용성"],
        "variables": {
            "target_url": "https://www.google.com",
            "output_file": "site_status.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "대상 사이트 접속", "params": {"url": "{{target_url}}"}},
            {"type": "wait", "label": "로드 대기", "params": {"ms": 5000}},
            {"type": "js_execute", "label": "페이지 성능 측정", "params": {"script": "JSON.stringify({title: document.title, url: location.href, loadTime: performance.timing.loadEventEnd - performance.timing.navigationStart, domElements: document.getElementsByTagName('*').length})", "variable_name": "perf_data"}},
            {"type": "screenshot", "label": "사이트 스크린샷", "params": {"fileName": "site_status.png"}},
            {"type": "save_json", "label": "성능 데이터 저장", "params": {"data": "{{perf_data}}", "filePath": "site_performance.json"}},
            {"type": "log", "label": "완료", "params": {"message": "사이트 점검 완료: {{target_url}}", "level": "info"}},
        ],
    },

    # ── 5. API 연동 데이터 수집 ──
    {
        "id": "api_data_collection",
        "category": "데이터 수집",
        "name": "REST API 데이터 수집",
        "description": "공개 REST API를 호출하여 데이터를 수집하고 JSON/Excel로 저장",
        "difficulty": "advanced",
        "estimated_time": "1-3분",
        "tags": ["API", "REST", "데이터수집"],
        "variables": {
            "api_url": "https://jsonplaceholder.typicode.com/posts",
            "output_file": "api_data.json",
        },
        "steps": [
            {"type": "url_navigate", "label": "API 베이스 페이지", "params": {"url": "https://jsonplaceholder.typicode.com"}},
            {"type": "wait", "label": "대기", "params": {"ms": 2000}},
            {"type": "http_request", "label": "API 호출", "params": {"url": "{{api_url}}", "method": "GET", "variable_name": "api_response"}},
            {"type": "save_json", "label": "JSON 저장", "params": {"data": "{{api_response}}", "filePath": "{{output_file}}"}},
            {"type": "log", "label": "완료", "params": {"message": "API 데이터 수집 완료", "level": "info"}},
        ],
    },

    # ── 6. 이커머스 상품 상세 수집 ──
    {
        "id": "product_detail_scrape",
        "category": "데이터 수집",
        "name": "상품 상세 정보 수집",
        "description": "쿠팡에서 검색 후 상품명, 가격 및 페이지 데이터를 종합 수집",
        "difficulty": "intermediate",
        "estimated_time": "2-5분",
        "tags": ["이커머스", "상품정보", "쿠팡"],
        "variables": {
            "search_query": "노트북 거치대",
            "output_file": "product_details.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "쿠팡 검색", "params": {"url": "https://www.coupang.com/np/search?component=&q={{search_query}}&channel=user"}},
            {"type": "wait", "label": "페이지 대기", "params": {"ms": 7000}},
            {"type": "text_extract", "label": "상품명 추출", "params": {"selector": "[class*=\"productName\"]", "variable_name": "product_names", "all": "true"}},
            {"type": "text_extract", "label": "가격 추출", "params": {"selector": "[class*=\"priceValue\"]", "variable_name": "product_prices", "all": "true"}},
            {"type": "js_execute", "label": "총 상품수 확인", "params": {"script": "document.querySelectorAll('[class*=\"productName\"]').length.toString()", "variable_name": "total_count"}},
            {"type": "screenshot", "label": "결과 캡처", "params": {"fileName": "product_list.png"}},
            {"type": "excel_write", "label": "상품명 저장", "params": {"filePath": "{{output_file}}", "data": "{{product_names}}", "sheet": "상품명"}},
            {"type": "excel_write", "label": "가격 저장", "params": {"filePath": "{{output_file}}", "data": "{{product_prices}}", "sheet": "가격"}},
            {"type": "log", "label": "완료", "params": {"message": "총 {{total_count}}개 상품 수집 완료", "level": "info"}},
        ],
    },

    # ── 7. 소셜 미디어 트렌드 수집 ──
    {
        "id": "social_trend_monitor",
        "category": "미디어 모니터링",
        "name": "소셜 트렌드 모니터링",
        "description": "네이버 실시간 검색어 및 트렌드 데이터를 수집하여 리포트 생성",
        "difficulty": "intermediate",
        "estimated_time": "2-4분",
        "tags": ["트렌드", "소셜", "네이버"],
        "variables": {
            "output_file": "trend_report.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "네이버 데이터랩", "params": {"url": "https://datalab.naver.com/keyword/realtimeList.naver"}},
            {"type": "wait", "label": "페이지 로드 대기", "params": {"ms": 5000}},
            {"type": "text_extract", "label": "트렌드 키워드 추출", "params": {"selector": "[class*=\"item_title\"], [class*=\"keyword\"]", "variable_name": "trend_keywords", "all": "true"}},
            {"type": "screenshot", "label": "트렌드 스크린샷", "params": {"fileName": "trend_snapshot.png"}},
            {"type": "excel_write", "label": "엑셀 저장", "params": {"filePath": "{{output_file}}", "data": "{{trend_keywords}}", "sheet": "트렌드"}},
            {"type": "log", "label": "완료", "params": {"message": "트렌드 데이터 수집 완료", "level": "info"}},
        ],
    },

    # ── 8. 네이버 뉴스 수집 + 이메일 전송 ──
    {
        "id": "naver_news_email",
        "category": "미디어 모니터링",
        "name": "네이버 뉴스 수집 → 이메일 전송",
        "description": "네이버 뉴스에서 최신 기사 5개를 수집하고, 정리된 리포트를 이메일로 전송",
        "difficulty": "intermediate",
        "estimated_time": "2-4분",
        "tags": ["뉴스", "이메일", "네이버", "자동화"],
        "variables": {
            "search_keyword": "인공지능",
            "recipient_email": "user@example.com",
            "output_file": "news_report.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "네이버 뉴스 검색", "params": {"url": "https://search.naver.com/search.naver?where=news&query={{search_keyword}}&sort=1"}},
            {"type": "wait", "label": "검색 결과 대기", "params": {"ms": 5000}},
            {"type": "js_execute", "label": "뉴스 데이터 수집 (JS)", "params": {
                "script": "(() => { const links = document.querySelectorAll('a[href]'); const seen = new Set(); const articles = []; for (const a of links) { const href = a.href || ''; const text = a.textContent.trim(); if (text.length < 10 || text.length > 200) continue; if (seen.has(href)) continue; if (/static|promotion|channelPromo/.test(href)) continue; if (!/article|newsView|articleView/.test(href)) continue; const p = a.parentElement ? a.parentElement.textContent.trim() : ''; if (p.length > text.length * 3) continue; seen.add(href); articles.push({ title: text, link: href }); } return JSON.stringify(articles.slice(0, 10)); })()",
                "variable_name": "news_raw",
            }},
            {"type": "js_execute", "label": "뉴스 데이터 분리", "params": {
                "script": "(() => { const raw = {{news_raw}}; const data = typeof raw === 'string' ? JSON.parse(raw) : raw; return JSON.stringify({ titles: data.map(d => d.title), links: data.map(d => d.link) }); })()",
                "variable_name": "news_parsed",
            }},
            {"type": "screenshot", "label": "뉴스 검색 스크린샷", "params": {"fileName": "naver_news.png"}},
            {"type": "excel_write", "label": "뉴스 엑셀 저장", "params": {
                "filePath": "{{output_file}}",
                "data": "{{news_raw}}",
                "sheet": "뉴스기사",
                "title": "네이버 뉴스 - {{search_keyword}}",
            }},
            {"type": "js_execute", "label": "이메일 본문 생성", "params": {
                "script": "(() => { const parsed = {{news_parsed}}; const data = typeof parsed === 'string' ? JSON.parse(parsed) : parsed; const titles = data.titles || []; const links = data.links || []; let html = '<h2>네이버 뉴스 리포트: {{search_keyword}}</h2>'; html += '<p>수집 시간: ' + new Date().toLocaleString('ko-KR') + '</p>'; html += '<table border=\"1\" cellpadding=\"8\" style=\"border-collapse:collapse; width:100%;\">'; html += '<tr style=\"background:#2F5496; color:white;\"><th>순위</th><th>제목</th></tr>'; const max = Math.min(titles.length, 10); for (let i = 0; i < max; i++) { const bg = i % 2 === 0 ? '#f8f9fa' : '#ffffff'; const link = links[i] || '#'; html += '<tr style=\"background:' + bg + '\"><td>' + (i+1) + '</td><td><a href=\"' + link + '\">' + titles[i] + '</a></td></tr>'; } html += '</table>'; html += '<br><p style=\"color:#666;\">이 메일은 RPA 자동화 시스템에서 발송되었습니다.</p>'; return html; })()",
                "variable_name": "email_body",
            }},
            {"type": "email_send", "label": "이메일 전송", "params": {
                "to": "{{recipient_email}}",
                "subject": "[RPA] 네이버 뉴스 리포트: {{search_keyword}} ({{__date__}})",
                "body": "{{email_body}}",
                "attachments": "{{output_file}}",
            }},
            {"type": "log", "label": "완료", "params": {"message": "뉴스 수집 + 이메일 전송 완료: {{search_keyword}}", "level": "info"}},
        ],
    },

    # ── 9. 쿠팡 상품 랭킹 Top 20 엑셀 추출 ──
    {
        "id": "coupang_product_ranking",
        "category": "데이터 수집",
        "name": "쿠팡 상품 랭킹 Top 20 엑셀 추출",
        "description": "쿠팡에서 검색어 기반 상품 랭킹을 수집하고, 상품명/가격/리뷰수를 포함한 리포트를 엑셀로 생성",
        "difficulty": "intermediate",
        "estimated_time": "3-5분",
        "tags": ["쿠팡", "랭킹", "이커머스", "엑셀"],
        "variables": {
            "search_query": "강아지 사료",
            "output_file": "coupang_ranking.xlsx",
            "max_items": "20",
        },
        "steps": [
            {"type": "url_navigate", "label": "쿠팡 검색", "params": {"url": "https://www.coupang.com/np/search?component=&q={{search_query}}&channel=user"}},
            {"type": "wait", "label": "봇 챌린지 대기", "params": {"ms": 8000}},
            {"type": "screenshot", "label": "검색 결과 캡처", "params": {"fileName": "coupang_search.png", "full_page": "false"}},
            {"type": "js_execute", "label": "상품 데이터 수집", "params": {
                "script": """
                    (() => {
                        const items = document.querySelectorAll('li.search-product, li[class*="search-product"]');
                        const results = [];
                        const max = Math.min(items.length, 20);
                        for (let i = 0; i < max; i++) {
                            const item = items[i];
                            const nameEl = item.querySelector('[class*="name"], [class*="Name"]');
                            const priceEl = item.querySelector('[class*="price-value"], [class*="priceValue"]');
                            const ratingEl = item.querySelector('[class*="rating"]');
                            const reviewEl = item.querySelector('[class*="rating-total-count"], [class*="ratingCount"]');

                            const name = nameEl ? nameEl.textContent.trim() : '상품명 없음';
                            const price = priceEl ? priceEl.textContent.trim().replace(/[^0-9,]/g, '') : '-';
                            const rating = ratingEl ? ratingEl.textContent.trim() : '-';
                            const reviews = reviewEl ? reviewEl.textContent.replace(/[()]/g, '').trim() : '0';

                            results.push({
                                '순위': i + 1,
                                '상품명': name.substring(0, 100),
                                '가격': price,
                                '평점': rating,
                                '리뷰수': reviews
                            });
                        }
                        return JSON.stringify(results);
                    })()
                """,
                "variable_name": "product_data",
            }},
            {"type": "excel_write", "label": "랭킹 엑셀 저장", "params": {
                "filePath": "{{output_file}}",
                "data": "{{product_data}}",
                "sheet": "상품랭킹",
                "title": "쿠팡 '{{search_query}}' Top 20 랭킹 ({{__date__}})",
                "style": "true",
                "auto_filter": "true",
            }},
            {"type": "screenshot", "label": "최종 결과 캡처", "params": {"fileName": "coupang_final.png"}},
            {"type": "log", "label": "완료", "params": {"message": "쿠팡 '{{search_query}}' Top 20 랭킹 수집 완료", "level": "info"}},
        ],
    },

    # ── 10. 다중 사이트 정보 교차 수집 ──
    {
        "id": "multi_site_comparison",
        "category": "비즈니스 인텔리전스",
        "name": "다중 사이트 비교 분석",
        "description": "여러 사이트에서 동일 키워드를 검색하고 결과를 교차 비교하여 리포트 생성",
        "difficulty": "advanced",
        "estimated_time": "5-10분",
        "tags": ["다중사이트", "비교분석", "크로스체크"],
        "variables": {
            "search_keyword": "전기차 배터리",
            "output_file": "cross_comparison.xlsx",
        },
        "steps": [
            # 사이트 1: 구글
            {"type": "url_navigate", "label": "구글 검색", "params": {"url": "https://www.google.com/search?q={{search_keyword}}"}},
            {"type": "wait", "label": "구글 대기", "params": {"ms": 5000}},
            {"type": "text_extract", "label": "구글 결과 수집", "params": {"selector": "h3", "variable_name": "google_results", "all": "true"}},
            {"type": "screenshot", "label": "구글 스크린샷", "params": {"fileName": "google_search.png"}},

            # 사이트 2: 네이버
            {"type": "url_navigate", "label": "네이버 검색", "params": {"url": "https://search.naver.com/search.naver?query={{search_keyword}}"}},
            {"type": "wait", "label": "네이버 대기", "params": {"ms": 5000}},
            {"type": "text_extract", "label": "네이버 결과 수집", "params": {"selector": "[class*=\"title\"]", "variable_name": "naver_results", "all": "true"}},
            {"type": "screenshot", "label": "네이버 스크린샷", "params": {"fileName": "naver_search.png"}},

            # 결과 저장
            {"type": "excel_write", "label": "구글 결과 저장", "params": {"filePath": "{{output_file}}", "data": "{{google_results}}", "sheet": "구글"}},
            {"type": "excel_write", "label": "네이버 결과 저장", "params": {"filePath": "{{output_file}}", "data": "{{naver_results}}", "sheet": "네이버"}},
            {"type": "log", "label": "완료", "params": {"message": "다중 사이트 비교 분석 완료: {{search_keyword}}", "level": "info"}},
        ],
    },

    # ── 11. AI 스마트 이메일 (뉴스 수집 → AI 메일 발송) ──
    {
        "id": "ai_news_email",
        "category": "커뮤니케이션",
        "name": "AI 뉴스 수집 메일 발송",
        "description": "네이버에서 뉴스를 수집하고, AI가 메일 내용을 자동 생성하여 수집 결과를 첨부 파일과 함께 발송",
        "difficulty": "intermediate",
        "estimated_time": "2-4분",
        "tags": ["AI메일", "뉴스수집", "자동발송", "첨부파일"],
        "variables": {
            "search_keyword": "인공지능",
            "recipient_email": "recipient@example.com",
            "output_file": "news_report.xlsx",
        },
        "steps": [
            {"type": "url_navigate", "label": "네이버 뉴스 검색", "params": {"url": "https://search.naver.com/search.naver?where=news&query={{search_keyword}}"}},
            {"type": "wait", "label": "페이지 로드 대기", "params": {"ms": 5000}},
            {"type": "js_execute", "label": "뉴스 기사 추출 (JS)", "params": {
                "script": "(() => { const links = document.querySelectorAll('a[href]'); const seen = new Set(); const articles = []; for (const a of links) { const href = a.href || ''; const text = a.textContent.trim(); if (text.length < 10 || text.length > 200) continue; if (seen.has(href)) continue; if (/static|promotion|channelPromo/.test(href)) continue; if (!/article|newsView|articleView/.test(href)) continue; const p = a.parentElement ? a.parentElement.textContent.trim() : ''; if (p.length > text.length * 3) continue; seen.add(href); articles.push({ title: text, link: href }); } return JSON.stringify(articles.slice(0, 10)); })()",
                "variable_name": "news_articles",
            }},
            {"type": "screenshot", "label": "뉴스 결과 스크린샷", "params": {"fileName": "news_screenshot.png"}},
            {"type": "excel_write", "label": "뉴스 엑셀 저장", "params": {"filePath": "{{output_file}}", "data": "{{news_articles}}", "sheet": "뉴스목록", "title": "{{search_keyword}} 뉴스 리포트"}},
            {"type": "smart_email_send", "label": "AI 메일 발송", "params": {
                "to": "{{recipient_email}}",
                "topic": "'{{search_keyword}}' 관련 최신 뉴스 {{__count_news_articles__}}건을 수집했습니다. 주요 기사 요약과 함께 첨부된 엑셀 파일과 스크린샷을 확인해 주세요.",
                "attachments": "{{output_file}}, news_screenshot.png",
                "tone": "formal",
                "language": "ko",
            }},
            {"type": "log", "label": "완료", "params": {"message": "AI 뉴스 메일 발송 완료: {{recipient_email}}", "level": "info"}},
        ],
    },

    # ── 12. 간단한 AI 이메일 전송 ──
    {
        "id": "simple_ai_email",
        "category": "커뮤니케이션",
        "name": "AI 스마트 이메일 전송",
        "description": "주제만 입력하면 AI가 전문적인 이메일을 자동 생성하여 발송합니다. 파일 첨부도 가능.",
        "difficulty": "beginner",
        "estimated_time": "30초-1분",
        "tags": ["AI메일", "자동생성", "간편발송"],
        "variables": {
            "recipient_email": "recipient@example.com",
            "email_topic": "이번 주 업무 진행 상황 보고",
        },
        "steps": [
            {"type": "smart_email_send", "label": "AI 이메일 생성 및 발송", "params": {
                "to": "{{recipient_email}}",
                "topic": "{{email_topic}}",
                "tone": "formal",
                "language": "ko",
            }},
            {"type": "log", "label": "완료", "params": {"message": "AI 이메일 발송 완료: {{recipient_email}}", "level": "info"}},
        ],
    },
]


def get_templates() -> List[Dict[str, Any]]:
    """모든 템플릿 반환 (steps 제외한 요약 정보만)."""
    summaries = []
    for t in TEMPLATES:
        summaries.append({
            "id": t["id"],
            "category": t["category"],
            "name": t["name"],
            "description": t["description"],
            "difficulty": t["difficulty"],
            "estimated_time": t["estimated_time"],
            "tags": t["tags"],
            "variables": t.get("variables", {}),
        })
    return summaries


def get_template_by_id(template_id: str) -> Dict[str, Any] | None:
    """ID로 특정 템플릿의 전체 정보 반환."""
    for t in TEMPLATES:
        if t["id"] == template_id:
            return t
    return None


def get_templates_by_category(category: str) -> List[Dict[str, Any]]:
    """카테고리별 템플릿 필터링."""
    return [t for t in TEMPLATES if t["category"] == category]


def get_all_categories() -> List[str]:
    """모든 카테고리 목록 반환."""
    return list(set(t["category"] for t in TEMPLATES))

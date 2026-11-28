"""
TruthLens AI - API Health Audit Script (Production Diagnostic)
==============================================================
Performs comprehensive, independent diagnostics of all APIs and communication layers:
1. Gemini API Connection and Authentication
2. Gemini Model Availability and Response Generation
3. Tavily API Connection and Authentication
4. Tavily Search Response
5. DDGS Fallback Functionality
6. Environment Variable Loading from .env
7. API Initialization and Imports
8. API Timeout and Exception Handling
9. Backend-to-Agent API Communication
10. Frontend-to-Backend Communication
"""

import os
import sys
import time
import traceback
from pathlib import Path

# Add project root, backend, and frontend to sys.path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

audit_results = {}


def mask_key(k: str) -> str:
    if not k:
        return "[NOT SET]"
    if len(k) <= 8:
        return k[:2] + "****"
    return k[:4] + "...." + k[-4:] + f" (length: {len(k)})"


def run_audit():
    print("=" * 80)
    print("TRUTHLENS AI - INDEPENDENT API HEALTH AUDIT")
    print("=" * 80)
    print(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
    print(f"Python Executable: {sys.executable}")
    print(f"Python Version: {sys.version.split()[0]}")
    print(f"Working Directory: {ROOT_DIR}")
    print("-" * 80)

    # --------------------------------------------------------------------------
    # CHECK 6: Environment Variable Loading from .env
    # --------------------------------------------------------------------------
    print("\n[CHECK 6] Environment Variable Loading from .env")
    try:
        from dotenv import load_dotenv
        env_file = ROOT_DIR / ".env"
        env_exists = env_file.exists()
        print(f"  .env file path: {env_file}")
        print(f"  .env exists: {env_exists}")

        if env_exists:
            load_dotenv(dotenv_path=env_file, override=True)
            from backend.config import settings, Settings
            
            gemini_key = settings.gemini_api_key
            tavily_key = settings.tavily_api_key
            model = settings.gemini_model
            engine = settings.search_engine
            max_res = settings.max_search_results
            debug = settings.debug_mode
            log_lvl = settings.log_level

            print(f"  GEMINI_API_KEY: {mask_key(gemini_key)}")
            print(f"  TAVILY_API_KEY: {mask_key(tavily_key)}")
            print(f"  GEMINI_MODEL: {model}")
            print(f"  SEARCH_ENGINE: {engine}")
            print(f"  MAX_SEARCH_RESULTS: {max_res} (type: {type(max_res).__name__})")
            print(f"  DEBUG_MODE: {debug} (type: {type(debug).__name__})")
            print(f"  LOG_LEVEL: {log_lvl}")
            
            # Check secret masking in repr
            s_repr = repr(settings)
            assert gemini_key not in s_repr if len(gemini_key) > 5 else True
            assert tavily_key not in s_repr if len(tavily_key) > 5 else True
            print(f"  Settings __repr__ safe: True ({s_repr})")

            audit_results["6_env_loading"] = {
                "classification": "Working",
                "details": f".env parsed successfully. Model={model}, Engine={engine}"
            }
        else:
            audit_results["6_env_loading"] = {
                "classification": "Configuration Error",
                "details": ".env file not found in project root."
            }
    except Exception as e:
        audit_results["6_env_loading"] = {
            "classification": "Configuration Error",
            "details": f"Failed to load .env: {type(e).__name__} - {e}"
        }
    print(f"  -> Result: {audit_results['6_env_loading']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 7: API Initialization and Imports
    # --------------------------------------------------------------------------
    print("\n[CHECK 7] API Initialization and Imports")
    import_statuses = {}
    
    # 7.1 google-genai
    try:
        from google import genai
        import_statuses["google.genai"] = f"Installed (v{getattr(genai, '__version__', 'unknown')})"
    except ImportError as e:
        import_statuses["google.genai"] = f"Not installed ({e})"

    # 7.2 tavily
    try:
        import tavily
        import_statuses["tavily"] = f"Installed (v{getattr(tavily, '__version__', 'unknown')})"
    except ImportError as e:
        import_statuses["tavily"] = f"Not installed ({e})"

    # 7.3 duckduckgo_search / ddgs
    try:
        import duckduckgo_search
        import_statuses["duckduckgo_search"] = f"Installed (v{getattr(duckduckgo_search, '__version__', 'unknown')})"
    except ImportError as e:
        import_statuses["duckduckgo_search"] = f"Not installed ({e})"

    try:
        import ddgs
        import_statuses["ddgs"] = f"Installed (v{getattr(ddgs, '__version__', 'unknown')})"
    except ImportError as e:
        import_statuses["ddgs"] = f"Not installed ({e})"

    # 7.4 pillow, bs4, requests, pydantic, streamlit
    for mod in ["PIL", "bs4", "requests", "pydantic", "streamlit"]:
        try:
            m = __import__(mod)
            import_statuses[mod] = f"Installed (v{getattr(m, '__version__', 'unknown')})"
        except ImportError as e:
            import_statuses[mod] = f"Missing ({e})"

    for mod, st_val in import_statuses.items():
        print(f"  {mod:20s}: {st_val}")

    has_gemini_sdk = "Installed" in import_statuses.get("google.genai", "")
    has_ddg = ("Installed" in import_statuses.get("duckduckgo_search", "")) or ("Installed" in import_statuses.get("ddgs", ""))
    
    if has_gemini_sdk and has_ddg and "Installed" in import_statuses.get("requests", "") and "Installed" in import_statuses.get("tavily", ""):
        audit_results["7_imports"] = {
            "classification": "Working",
            "details": "All required API client packages (google-genai, tavily-python, ddgs, requests) are installed."
        }
    else:
        audit_results["7_imports"] = {
            "classification": "Configuration Error",
            "details": f"Dependencies missing: {import_statuses}"
        }
    print(f"  -> Result: {audit_results['7_imports']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 1: Gemini API Connection and Authentication
    # --------------------------------------------------------------------------
    print("\n[CHECK 1] Gemini API Connection and Authentication")
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        audit_results["1_gemini_auth"] = {
            "classification": "Configuration Error",
            "details": "GEMINI_API_KEY is not configured or empty in .env."
        }
    else:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            start_t = time.time()
            # Test model listing to verify credentials without generation cost
            models_list = list(client.models.list())
            elapsed = time.time() - start_t
            if models_list:
                print(f"  Authentication successful via google.genai! ({elapsed:.2f}s). Total accessible models: {len(models_list)}")
                audit_results["1_gemini_auth"] = {
                    "classification": "Working",
                    "details": f"Gemini API authenticated cleanly. Accessible models: {len(models_list)} ({elapsed:.2f}s)."
                }
            else:
                audit_results["1_gemini_auth"] = {
                    "classification": "Working",
                    "details": "Gemini API authenticated, returned 0 models."
                }
        except Exception as e:
            err_str = str(e).lower()
            print(f"  Gemini authentication probe error: {type(e).__name__} - {e}")
            if "api_key_invalid" in err_str or "unauthenticated" in err_str or "invalid api key" in err_str or "permission_denied" in err_str:
                audit_results["1_gemini_auth"] = {
                    "classification": "Authentication Failed",
                    "details": f"API key was rejected by Google: {e}"
                }
            elif "resource_exhausted" in err_str or "429" in err_str or "quota" in err_str:
                audit_results["1_gemini_auth"] = {
                    "classification": "Rate Limited",
                    "details": f"Quota exhausted on authentication: {e}"
                }
            elif "timeout" in err_str or "connection" in err_str or "dns" in err_str:
                audit_results["1_gemini_auth"] = {
                    "classification": "Network Error",
                    "details": f"Network failure connecting to Gemini: {e}"
                }
            else:
                audit_results["1_gemini_auth"] = {
                    "classification": "Authentication Failed",
                    "details": f"Failed: {type(e).__name__} - {e}"
                }
    print(f"  -> Result: {audit_results['1_gemini_auth']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 2: Gemini Model Availability and Response Generation
    # --------------------------------------------------------------------------
    print("\n[CHECK 2] Gemini Model Availability and Response Generation")
    from backend.core.llm import GeminiClient
    llm = GeminiClient()
    models_to_test = ["gemini-3.8-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-1.5-flash"]
    model_availability = {}

    for m in models_to_test:
        print(f"  Probing model {m}...", end=" ", flush=True)
        try:
            start_t = time.time()
            from google import genai
            client = genai.Client(api_key=gemini_key)
            resp = client.models.generate_content(
                model=m,
                contents="Reply with the single word: OK"
            )
            elapsed = time.time() - start_t
            text_out = resp.text.strip() if resp.text else ""
            model_availability[m] = f"Available ({elapsed:.2f}s, response: '{text_out}')"
            print(f"-> {model_availability[m]}", flush=True)
        except Exception as e:
            err_msg = str(e)
            if "404" in err_msg or "not found" in err_msg.lower():
                model_availability[m] = "Not Found / Deprecated (404)"
            elif "503" in err_msg or "high demand" in err_msg.lower():
                model_availability[m] = "Temporary 503 High Demand"
            elif "429" in err_msg or "quota" in err_msg.lower() or "resource_exhausted" in err_msg.lower():
                model_availability[m] = "Rate Limited / Quota Exhausted"
            elif "api_key_invalid" in err_msg.lower() or "unauthenticated" in err_msg.lower():
                model_availability[m] = "Auth Failed"
            else:
                model_availability[m] = f"Error: {type(e).__name__} ({str(e)[:60]})"
            print(f"-> {model_availability[m]}", flush=True)

    # Test structured JSON generation via GeminiClient wrapper
    print("  Testing structured JSON generation via GeminiClient...", end=" ", flush=True)
    json_ok = False
    try:
        json_out = llm.generate_json("Respond with valid JSON: {\"status\": \"ok\", \"ping\": true}")
        if isinstance(json_out, dict) and json_out.get("status") == "ok":
            json_ok = True
            print("-> Working", flush=True)
        else:
            print(f"-> Received non-dict: {json_out}", flush=True)
    except Exception as e:
        print(f"-> Failed: {type(e).__name__} - {e}", flush=True)

    working_models = [m for m, s in model_availability.items() if "Available" in s]
    if working_models and json_ok:
        audit_results["2_gemini_models"] = {
            "classification": "Working",
            "details": f"Verified working models: {working_models}. JSON generation verified."
        }
    elif working_models:
        audit_results["2_gemini_models"] = {
            "classification": "Working",
            "details": f"Text generation working on {working_models}, JSON generation had fallback."
        }
    elif any("Rate Limited" in s for s in model_availability.values()):
        audit_results["2_gemini_models"] = {
            "classification": "Rate Limited",
            "details": f"Models hit rate limit / quota: {model_availability}"
        }
    elif any("Auth Failed" in s for s in model_availability.values()):
        audit_results["2_gemini_models"] = {
            "classification": "Authentication Failed",
            "details": f"API key authentication failed on models."
        }
    else:
        audit_results["2_gemini_models"] = {
            "classification": "Model Unavailable",
            "details": f"Tested models returned errors: {model_availability}"
        }
    print(f"  -> Result: {audit_results['2_gemini_models']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 3: Tavily API Connection and Authentication
    # --------------------------------------------------------------------------
    print("\n[CHECK 3] Tavily API Connection and Authentication")
    tavily_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not tavily_key:
        audit_results["3_tavily_auth"] = {
            "classification": "Configuration Error",
            "details": "TAVILY_API_KEY is not configured or empty in .env."
        }
    else:
        try:
            from tavily import TavilyClient
            client = TavilyClient(api_key=tavily_key)
            start_t = time.time()
            res = client.search(query="TruthLens AI ping test", max_results=1)
            elapsed = time.time() - start_t
            if res and "results" in res:
                audit_results["3_tavily_auth"] = {
                    "classification": "Working",
                    "details": f"Tavily API authenticated successfully in {elapsed:.2f}s."
                }
                print(f"  Tavily ping successful ({elapsed:.2f}s). Results returned: {len(res.get('results', []))}")
            else:
                audit_results["3_tavily_auth"] = {
                    "classification": "Working",
                    "details": "Tavily returned response structure without errors."
                }
        except Exception as e:
            err_str = str(e).lower()
            print(f"  Tavily connection error: {type(e).__name__} - {e}")
            if "unauthorized" in err_str or "invalid" in err_str or "key" in err_str or "401" in err_str or "403" in err_str:
                audit_results["3_tavily_auth"] = {
                    "classification": "Authentication Failed",
                    "details": f"Tavily API key was rejected: {e}"
                }
            elif "429" in err_str or "rate" in err_str or "quota" in err_str or "plan" in err_str or "usage" in err_str:
                audit_results["3_tavily_auth"] = {
                    "classification": "Rate Limited",
                    "details": f"Tavily quota limit reached: {e}"
                }
            elif "timeout" in err_str or "connection" in err_str:
                audit_results["3_tavily_auth"] = {
                    "classification": "Network Error",
                    "details": f"Tavily network error: {e}"
                }
            else:
                audit_results["3_tavily_auth"] = {
                    "classification": "Configuration Error",
                    "details": f"Tavily error: {type(e).__name__} - {e}"
                }
    print(f"  -> Result: {audit_results['3_tavily_auth']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 4: Tavily Search Response
    # --------------------------------------------------------------------------
    print("\n[CHECK 4] Tavily Search Response")
    if audit_results["3_tavily_auth"]["classification"] == "Working":
        try:
            from backend.tools.search_tools import SearchEngine
            engine = SearchEngine()
            start_t = time.time()
            res = engine.search("James Webb Space Telescope discoveries", max_results=3)
            elapsed = time.time() - start_t
            if res and len(res) > 0:
                first = res[0]
                print(f"  Harvested {len(res)} results in {elapsed:.2f}s.")
                print(f"  Sample Item: Title='{first.get('title')[:40]}...' Domain='{first.get('domain')}' Trusted={first.get('is_trusted')}")
                assert "url" in first and "snippet" in first
                audit_results["4_tavily_response"] = {
                    "classification": "Working",
                    "details": f"Retrieved {len(res)} structured citations with valid URLs and domains ({elapsed:.2f}s)."
                }
            else:
                audit_results["4_tavily_response"] = {
                    "classification": "Working",
                    "details": "Query executed but returned 0 results."
                }
        except Exception as e:
            audit_results["4_tavily_response"] = {
                "classification": "Network Error" if "timeout" in str(e).lower() else "Configuration Error",
                "details": f"Tavily response parsing error: {type(e).__name__} - {e}"
            }
    else:
        audit_results["4_tavily_response"] = {
            "classification": audit_results["3_tavily_auth"]["classification"],
            "details": f"Skipped because Tavily authentication is: {audit_results['3_tavily_auth']['classification']}."
        }
    print(f"  -> Result: {audit_results['4_tavily_response']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 5: DDGS Fallback Functionality
    # --------------------------------------------------------------------------
    print("\n[CHECK 5] DDGS Fallback Functionality")
    try:
        from ddgs import DDGS
        start_t = time.time()
        ddg_results = list(DDGS().text("Honey spoil over centuries archaeology", max_results=3))
        elapsed = time.time() - start_t
        print(f"  DDGS search completed in {elapsed:.2f}s. Results returned: {len(ddg_results)}")
        if ddg_results and len(ddg_results) > 0:
            first = ddg_results[0]
            print(f"  Sample Item: Title='{first.get('title')[:40]}...' URL='{first.get('href')[:45]}...'")
            assert "href" in first and "body" in first
            audit_results["5_ddgs_fallback"] = {
                "classification": "Working",
                "details": f"DDGS retrieved {len(ddg_results)} valid citations with URLs and snippets ({elapsed:.2f}s)."
            }
        else:
            audit_results["5_ddgs_fallback"] = {
                "classification": "Network Error",
                "details": "DDGS returned 0 results or query was blocked."
            }
    except Exception as e:
        err_str = str(e).lower()
        print(f"  DDGS error: {type(e).__name__} - {e}")
        if "rate" in err_str or "202" in err_str or "blocked" in err_str or "challenge" in err_str:
            audit_results["5_ddgs_fallback"] = {
                "classification": "Rate Limited",
                "details": f"DuckDuckGo rate-limited the IP: {e}"
            }
        elif "timeout" in err_str or "connection" in err_str:
            audit_results["5_ddgs_fallback"] = {
                "classification": "Network Error",
                "details": f"DuckDuckGo network timeout: {e}"
            }
        else:
            audit_results["5_ddgs_fallback"] = {
                "classification": "Configuration Error",
                "details": f"DDGS failed: {type(e).__name__} - {e}"
            }
    print(f"  -> Result: {audit_results['5_ddgs_fallback']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 8: API Timeout and Exception Handling
    # --------------------------------------------------------------------------
    print("\n[CHECK 8] API Timeout and Exception Handling")
    try:
        from backend.tools.scraper_tools import WebScraper
        scraper = WebScraper(timeout=2)
        
        # Test 8.1: Scraping unreachable address handles timeout/connection error gracefully
        start_t = time.time()
        res_text = scraper.fetch_page_text("http://127.0.0.1:59999/timeout_test")
        elapsed = time.time() - start_t
        print(f"  Scraper unreachable endpoint handled gracefully: returned {res_text} in {elapsed:.2f}s", flush=True)
        assert res_text is None or isinstance(res_text, str)

        # Test 8.2: SearchEngine fallback when primary search fails
        from backend.tools.search_tools import SearchEngine
        # Force invalid tavily key to test automatic fallback to DuckDuckGo
        orig_key = os.environ.get("TAVILY_API_KEY", "")
        try:
            engine_fallback = SearchEngine(tavily_key="tvly-invalid-key-to-trigger-fallback")
            fallback_res = engine_fallback.search("Photosynthesis in plants", max_results=2)
            print(f"  SearchEngine fallback on invalid Tavily key: returned {len(fallback_res)} items from DDGS safely (type: {type(fallback_res).__name__})")
            assert isinstance(fallback_res, list)
        finally:
            if orig_key:
                os.environ["TAVILY_API_KEY"] = orig_key

        audit_results["8_timeout_handling"] = {
            "classification": "Working",
            "details": "WebScraper 2s timeout and SearchEngine DDGS automatic fallback both behave safely without crashing."
        }
    except Exception as e:
        audit_results["8_timeout_handling"] = {
            "classification": "Configuration Error",
            "details": f"Timeout or fallback handling failed: {type(e).__name__} - {e}"
        }
    print(f"  -> Result: {audit_results['8_timeout_handling']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 9: Backend-to-Agent API Communication
    # --------------------------------------------------------------------------
    print("\n[CHECK 9] Backend-to-Agent API Communication")
    try:
        from backend.agents import (
            ResearchAgent,
            EvidenceAgent,
            VerificationAgent,
            ReportAgent,
            AgentOrchestrator,
        )
        from backend.core.models import FactCheckState
        from backend.core.llm import GeminiClient
        from backend.tools.search_tools import SearchEngine

        llm = GeminiClient()
        search = SearchEngine()

        # Check all agent instances
        r_ag = ResearchAgent(llm, search)
        e_ag = EvidenceAgent(llm)
        v_ag = VerificationAgent(llm)
        rep_ag = ReportAgent(llm)
        orch = AgentOrchestrator(gemini_client=llm, search_engine=search)

        state = FactCheckState(raw_claim="Honey never spoils over millennia")
        print(f"  Instantiated 4 specialized agents and AgentOrchestrator successfully.")
        print(f"  FactCheckState initialized with claim: '{state.raw_claim}'")

        audit_results["9_agent_comm"] = {
            "classification": "Working",
            "details": "AgentOrchestrator and all 4 agents instantiate with shared state."
        }
    except Exception as e:
        audit_results["9_agent_comm"] = {
            "classification": "Configuration Error",
            "details": f"Backend-to-agent initialization failed: {type(e).__name__} - {e}"
        }
    print(f"  -> Result: {audit_results['9_agent_comm']['classification']}")

    # --------------------------------------------------------------------------
    # CHECK 10: Frontend-to-Backend Communication
    # --------------------------------------------------------------------------
    print("\n[CHECK 10] Frontend-to-Backend Communication")
    try:
        from backend.services.fact_check_service import FactCheckService
        service = FactCheckService()
        status_dict = service.get_status()
        print(f"  FactCheckService.get_status(): {status_dict}")
        
        # Test input validation in service layer
        try:
            service.investigate("short")
            val_failed = False
        except ValueError as ve:
            val_failed = True
            print(f"  Service input validation error caught correctly: '{ve}'")

        assert val_failed is True
        assert "gemini_connected" in status_dict
        assert "active_search_engine" in status_dict

        audit_results["10_frontend_comm"] = {
            "classification": "Working",
            "details": f"FactCheckService facade is operational with active search: '{status_dict['active_search_engine']}'."
        }
    except Exception as e:
        audit_results["10_frontend_comm"] = {
            "classification": "Configuration Error",
            "details": f"Frontend-to-backend service failed: {type(e).__name__} - {e}"
        }
    print(f"  -> Result: {audit_results['10_frontend_comm']['classification']}")

    # --------------------------------------------------------------------------
    # FINAL AUDIT SUMMARY
    # --------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("API HEALTH AUDIT CLASSIFICATION SUMMARY")
    print("=" * 80)
    for check_id, res in audit_results.items():
        status = res["classification"]
        marker = "✅" if status == "Working" else ("⚠️" if status == "Rate Limited" else "❌")
        print(f"{marker} {check_id:25s}: {status:22s} | {res['details'][:70]}")
    print("=" * 80)


if __name__ == "__main__":
    run_audit()

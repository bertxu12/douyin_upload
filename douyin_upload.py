# douyin_upload.py - 2025年11月25日 抖音上传终极版

import os
import time
import pickle
import argparse
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import logging

COOKIE_FILE = "douyin_cookies.pkl"
HEADLESS = False
AUTO_PUBLISH = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    datefmt='%H:%M:%S'
)
log = logging.getLogger(__name__)


def create_driver():
    """创建Edge浏览器驱动"""
    options = EdgeOptions()
    options.use_chromium = True
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    if HEADLESS:
        options.add_argument("--headless=new")

    driver = webdriver.Edge(service=EdgeService(), options=options)

    # 反爬虫检测
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => false});
            window.chrome = {runtime:{}, app:{}, webstore:{}};
            Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh']});
            Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
        """
    })

    return driver


def load_or_login(driver):
    """加载Cookie或首次登录"""
    if Path(COOKIE_FILE).exists():
        driver.get("https://creator.douyin.com")
        cookies = pickle.load(open(COOKIE_FILE, "rb"))

        for c in cookies:
            if 'expiry' in c:
                c['expiry'] = int(c['expiry'])
            driver.add_cookie(c)

        driver.get("https://creator.douyin.com/creator/content/post")
        time.sleep(4)
        log.info("✅ Cookie 登录成功")
        return

    # 首次手动扫码
    driver.get("https://creator.douyin.com/creator/content/post")
    print("\n" + "=" * 60)
    print("首次使用,请扫码登录抖音创作者中心...")
    print("=" * 60)
    input("登录成功后按回车继续...")

    pickle.dump(driver.get_cookies(), open(COOKIE_FILE, "wb"))
    log.info("✅ Cookie 已保存,下次将自动登录")


def upload_video(driver, video_path: str, title: str, topics=None):
    """上传视频到抖音 - 多策略尝试"""
    if topics is None:
        topics = []

    # 检查文件是否存在
    video_file = Path(video_path)
    if not video_file.exists():
        log.error(f"❌ 视频文件不存在: {video_path}")
        return False

    abs_path = str(video_file.resolve())
    log.info(f"📁 准备上传: {video_file.name}")
    log.info(f"📍 完整路径: {abs_path}")

    # 刷新到发布页面
    driver.get("https://creator.douyin.com/creator/content/post")
    time.sleep(5)

    # 保存调试截图
    driver.save_screenshot("page_loaded.png")
    log.info("💾 页面截图已保存: page_loaded.png")

    # 关键: 先点击"高清发布"按钮进入上传页面
    log.info("🖱️ 正在点击'高清发布'按钮...")
    try:
        # 尝试多种可能的定位方式
        publish_button_selectors = [
            (By.XPATH, "//button[contains(., '高清发布')]"),
            (By.XPATH, "//*[contains(text(), '高清发布')]"),
            (By.XPATH, "//div[contains(text(), '高清发布')]"),
            (By.CSS_SELECTOR, "button[class*='publish']"),
        ]

        clicked = False
        for selector_type, selector_value in publish_button_selectors:
            try:
                publish_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((selector_type, selector_value))
                )
                driver.execute_script("arguments[0].scrollIntoView(true);", publish_btn)
                time.sleep(0.5)
                driver.execute_script("arguments[0].click();", publish_btn)
                log.info(f"✅ 成功点击'高清发布'按钮: {selector_value}")
                clicked = True
                time.sleep(3)  # 等待上传弹窗/页面加载
                break
            except:
                continue

        if not clicked:
            log.warning("⚠️ 未找到'高清发布'按钮,尝试直接查找上传控件")
        else:
            # 点击后保存截图
            driver.save_screenshot("after_click_publish.png")
            log.info("💾 点击'高清发布'后截图: after_click_publish.png")

    except Exception as e:
        log.warning(f"⚠️ 点击'高清发布'按钮失败: {e}")

    # 策略1: 点击"上传视频"按钮触发文件选择
    try:
        log.info("🔍 策略1: 点击'上传视频'按钮触发文件选择...")

        # 尝试点击底部的粉红色"上传视频"按钮
        upload_button_selectors = [
            (By.XPATH, "//button[contains(., '上传视频')]"),
            (By.XPATH, "//*[contains(text(), '上传视频')]"),
            (By.XPATH, "//button[contains(@class, 'semi-button')]"),
        ]

        clicked = False
        for selector_type, selector_value in upload_button_selectors:
            try:
                upload_btn = driver.find_element(selector_type, selector_value)
                driver.execute_script("arguments[0].scrollIntoView(true);", upload_btn)
                time.sleep(0.5)
                log.info(f"🖱️ 尝试点击: {selector_value}")
                driver.execute_script("arguments[0].click();", upload_btn)
                log.info("✅ 成功点击'上传视频'按钮")
                clicked = True
                time.sleep(2)
                break
            except Exception as e:
                log.debug(f"   该选择器失败: {e}")
                continue

        if not clicked:
            # 尝试点击中间的上传区域
            log.info("🖱️ 尝试点击中间的拖拽上传区域...")
            try:
                upload_area = driver.find_element(By.XPATH, "//*[contains(text(), '点击上传')]")
                driver.execute_script("arguments[0].click();", upload_area)
                log.info("✅ 成功点击上传区域")
                time.sleep(2)
            except:
                log.warning("⚠️ 未能点击上传区域")

        # 等待文件选择器input出现
        time.sleep(1)

        # 查找生成的input
        inputs_info = driver.execute_script("""
            let inputs = document.querySelectorAll('input[type="file"]');
            let info = [];
            inputs.forEach((inp, idx) => {
                info.push({
                    index: idx,
                    id: inp.id,
                    name: inp.name,
                    accept: inp.accept,
                    display: window.getComputedStyle(inp).display,
                    visibility: window.getComputedStyle(inp).visibility
                });
            });
            return info;
        """)
        log.info(f"📊 找到 {len(inputs_info)} 个文件input:")
        for info in inputs_info:
            log.info(f"  - Input {info['index']}: id={info['id']}, accept={info['accept']}, display={info['display']}")

        if not inputs_info:
            log.error("❌ 点击后仍未找到文件上传input!")
            driver.save_screenshot("no_input_after_click.png")
            log.info("💾 错误截图: no_input_after_click.png")
            return False

        # 尝试找到视频上传input
        upload_input = None
        try:
            upload_input = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file'][accept*='video']"))
            )
            log.info("✅ 找到视频上传input (accept包含video)")
        except TimeoutException:
            log.warning("⚠️ 未找到带video accept的input,尝试使用第一个file input")
            upload_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")

        # 强制显示input (即使不可见也能用)
        driver.execute_script("""
            arguments[0].style.display = 'block';
            arguments[0].style.visibility = 'visible';
            arguments[0].style.opacity = '1';
            arguments[0].style.position = 'relative';
            arguments[0].style.zIndex = '99999';
        """, upload_input)

        log.info("📤 正在发送文件路径到input...")
        upload_input.send_keys(abs_path)
        log.info(f"✅ 已提交文件路径")

        # 等待一下让页面反应
        time.sleep(3)
        driver.save_screenshot("after_send_keys.png")
        log.info("💾 上传后截图: after_send_keys.png")

    except Exception as e:
        log.error(f"❌ 策略1失败: {e}")
        driver.save_screenshot("strategy1_error.png")

        # 策略2: 尝试点击上传区域再上传
        try:
            log.info("🔍 策略2: 尝试点击上传按钮/区域...")

            # 常见的上传按钮文字
            upload_texts = ["上传视频", "点击上传", "选择视频", "上传"]
            clicked = False

            for text in upload_texts:
                try:
                    upload_btn = driver.find_element(By.XPATH, f"//*[contains(text(), '{text}')]")
                    driver.execute_script("arguments[0].scrollIntoView(true);", upload_btn)
                    time.sleep(0.5)
                    driver.execute_script("arguments[0].click();", upload_btn)
                    log.info(f"✅ 点击了包含'{text}'的元素")
                    clicked = True
                    time.sleep(2)
                    break
                except:
                    continue

            if not clicked:
                log.warning("⚠️ 未找到上传按钮,尝试直接操作input")

            # 再次尝试发送文件
            upload_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            driver.execute_script("""
                arguments[0].style.cssText = 'display:block !important; visibility:visible !important; opacity:1 !important;';
            """, upload_input)
            upload_input.send_keys(abs_path)
            log.info("✅ 策略2: 文件已发送")
            time.sleep(3)

        except Exception as e2:
            log.error(f"❌ 策略2也失败: {e2}")
            driver.save_screenshot("all_strategies_failed.png")
            log.info("💾 完整失败截图: all_strategies_failed.png")
            log.error("❌ 所有上传策略均失败,请检查截图查看页面状态")
            return False

    # 等待视频处理完成
    try:
        log.info("⏳ 等待视频上传+处理中(最长10分钟)...")
        log.info("💡 请观察浏览器窗口,如果看到上传进度条说明成功了!")

        # 尝试多种可能的发布按钮定位方式
        publish_btn = None
        wait_time = 600

        selectors = [
            (By.XPATH, "//button[contains(., '发布')]"),
            (By.XPATH, "//button[contains(., '完成')]"),
            (By.XPATH, "//button//span[text()='发布']"),
            (By.CSS_SELECTOR, "button[class*='publish']"),
        ]

        for selector_type, selector_value in selectors:
            try:
                publish_btn = WebDriverWait(driver, wait_time).until(
                    EC.element_to_be_clickable((selector_type, selector_value))
                )
                log.info(f"✅ 找到发布按钮: {selector_value}")
                break
            except TimeoutException:
                continue

        if not publish_btn:
            log.error("❌ 未找到发布按钮,可能上传失败或处理超时")
            driver.save_screenshot("no_publish_button.png")
            return False

        log.info("✅ 视频处理完成!")
        driver.save_screenshot("video_ready.png")

    except Exception as e:
        log.error(f"❌ 视频处理超时或出错: {e}")
        driver.save_screenshot("processing_error.png")
        return False

    # 填写标题
    try:
        log.info(f"✏️ 填写标题: {title}")

        # 多种标题输入框定位方式
        title_elem = None
        title_selectors = [
            (By.XPATH, "//div[@contenteditable='true' and contains(@placeholder, '标题')]"),
            (By.XPATH, "//div[@contenteditable='true']"),
            (By.CSS_SELECTOR, "div[contenteditable='true']"),
        ]

        for selector_type, selector_value in title_selectors:
            try:
                title_elem = driver.find_element(selector_type, selector_value)
                break
            except:
                continue

        if title_elem:
            driver.execute_script("arguments[0].focus(); arguments[0].innerText = '';", title_elem)
            time.sleep(0.5)
            title_elem.send_keys(title)
            log.info("✅ 标题已填写")
        else:
            log.warning("⚠️ 未找到标题输入框,请手动填写")

    except Exception as e:
        log.warning(f"⚠️ 标题填写失败(可手动填写): {e}")

    # 发布视频
    if AUTO_PUBLISH:
        try:
            log.info("📢 正在自动发布...")
            driver.execute_script("arguments[0].click();", publish_btn)
            time.sleep(8)
            log.info("✅ 视频已发布!")
            return True

        except Exception as e:
            log.error(f"❌ 自动发布失败: {e}")
            return False
    else:
        log.info("⏸️ 上传完成,请手动点击发布按钮")
        log.info("💡 提示: 使用 --auto 参数可自动发布")
        log.info("💤 等待10分钟供手动操作...")
        time.sleep(600)
        return True


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="抖音批量上传工具")

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-v", "--video", help="单个视频文件路径")
    group.add_argument("-d", "--dir", help="批量上传文件夹路径")

    parser.add_argument("-t", "--title", default="{name}", help="标题模板 (使用{name}代表文件名)")
    parser.add_argument("--topic", nargs="*", default=[], help="话题标签")
    parser.add_argument("--auto", action="store_true", help="自动发布(默认需手动点击)")

    args = parser.parse_args()

    # 设置全局发布开关
    if args.auto:
        global AUTO_PUBLISH
        AUTO_PUBLISH = True
        log.info("🤖 已启用自动发布模式")

    driver = None

    try:
        # 创建浏览器
        log.info("🚀 启动浏览器...")
        driver = create_driver()

        # 登录
        load_or_login(driver)

        # 获取视频列表
        if args.video:
            videos = [args.video]
        else:
            video_dir = Path(args.dir)
            if not video_dir.exists():
                log.error(f"❌ 文件夹不存在: {args.dir}")
                return

            videos = [
                str(p) for p in video_dir.iterdir()
                if p.suffix.lower() in {".mp4", ".mov", ".avi", ".flv"}
            ]

            if not videos:
                log.error(f"❌ 文件夹中没有找到视频文件: {args.dir}")
                return

        log.info(f"📋 共找到 {len(videos)} 个视频待上传\n")

        # 逐个上传
        success_count = 0
        for i, video_path in enumerate(videos, 1):
            log.info(f"\n{'=' * 80}")
            log.info(f"开始第 {i}/{len(videos)} 个视频")
            log.info(f"{'=' * 80}")

            # 生成标题
            name = Path(video_path).stem
            title = args.title.replace("{name}", name)

            # 上传
            if upload_video(driver, video_path, title, args.topic):
                success_count += 1
                log.info(f"✅ 第 {i} 个视频成功! ({success_count}/{i})")
            else:
                log.error(f"❌ 第 {i} 个视频失败!")

            # 间隔时间避免风控
            if i < len(videos):
                wait_time = 5
                log.info(f"⏳ 等待 {wait_time} 秒后继续下一个...")
                time.sleep(wait_time)

        # 总结
        log.info(f"\n{'=' * 80}")
        log.info(f"🎉 全部完成! 成功: {success_count}/{len(videos)}")
        log.info(f"{'=' * 80}\n")

    except KeyboardInterrupt:
        log.info("\n⚠️ 用户中断操作")

    except Exception as e:
        log.error(f"❌ 程序异常: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if driver:
            input("\n按回车关闭浏览器...")
            log.info("🔚 关闭浏览器")
            driver.quit()


if __name__ == "__main__":
    main()
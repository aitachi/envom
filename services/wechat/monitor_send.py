# Author: Aitachi
# Contact: 44158892@qq.com

"""
企业微信聊天监控服务 - 重构版
使用统一配置管理和企业微信客户端
"""

import json
import time
import os
import socket
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# 添加项目路径
current_file = Path(__file__).resolve()
project_root = current_file.parent.parent.parent
import sys
sys.path.insert(0, str(project_root))

try:
    from services.wechat.send_chat import wechat_notification_service
    from config.settings import get_config
    from utils.logger import setup_logger
    from utils.path_helper import get_project_root
except ImportError as e:
    print(f"导入模块失败: {e}")
    sys.exit(1)

logger = setup_logger(__name__)


class MCPClient:
    """MCP客户端"""

    def __init__(self, host: str = "localhost", port: int = 8003):
        """
        初始化MCP客户端
        :param host: 服务器地址
        :param port: 服务器端口
        """
        self.host = host
        self.port = port
        self.timeout = 30

    def call_service(self, service_name: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        调用MCP服务
        :param service_name: 服务名称
        :param params: 参数
        :return: 响应字典
        """
        try:
            request = {
                "method": "call_tool",
                "params": {
                    "name": service_name,
                    "arguments": params or {}
                },
                "id": str(int(time.time()))
            }

            request_data = json.dumps(request, ensure_ascii=False)

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)

            sock.connect((self.host, self.port))
            sock.sendall(request_data.encode('utf-8'))

            response_data = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response_data += chunk

                try:
                    json.loads(response_data.decode('utf-8'))
                    break
                except json.JSONDecodeError:
                    continue

            sock.close()

            if response_data:
                response = json.loads(response_data.decode('utf-8'))
                return response
            else:
                return {"success": False, "error": "无响应数据"}

        except socket.timeout:
            logger.error(f"MCP服务调用超时: {service_name}")
            return {"success": False, "error": "连接超时"}
        except ConnectionRefusedError:
            logger.error(f"MCP服务连接被拒绝: {self.host}:{self.port}")
            return {"success": False, "error": "连接被拒绝"}
        except Exception as e:
            logger.error(f"MCP服务调用异常: {str(e)}")
            return {"success": False, "error": str(e)}


class ChatMonitor:
    """聊天监控服务类"""

    def __init__(self, json_file_path: Optional[str] = None, check_interval: int = 1):
        """
        初始化聊天监控服务
        :param json_file_path: 聊天文件路径
        :param check_interval: 检查间隔（秒）
        """
        self.config = get_config()
        self.project_root = get_project_root()

        if json_file_path is None:
            self.json_file_path = self.project_root / "chat.json"
        else:
            self.json_file_path = Path(json_file_path)

        self.memory_file_path = self.config.data_dir / "memory_update.json"
        self.check_interval = check_interval
        self.last_modified_time = 0
        self.last_processed_timestamp = 0
        self.last_memory_check = 0
        self.memory_check_interval = 30

        # 从配置获取用户列表，如果没有配置则使用默认值
        self.approval_users = self.config.wechat.admin_users or ['chu', 'llm-aitachi']
        self.pricing_users = self.config.wechat.default_users or ['llm-aitachi', 'hei']
        self.notification_recipients = self.config.wechat.default_users or ['hei', 'llm-aitachi']

        self.mcp_client = MCPClient()

        logger.info(f"聊天监控服务初始化完成")
        logger.info(f"  - 审批用户: {self.approval_users}")
        logger.info(f"  - 定价用户: {self.pricing_users}")
        logger.info(f"  - 通知接收者: {self.notification_recipients}")

    def normalize_username(self, username: Optional[str]) -> str:
        """标准化用户名"""
        return username.lower() if username else ""

    def is_approval_user(self, username: Optional[str]) -> bool:
        """检查是否是审批用户"""
        normalized = self.normalize_username(username)
        return normalized in [u.lower() for u in self.approval_users]

    def is_pricing_user(self, username: Optional[str]) -> bool:
        """检查是否是定价用户"""
        normalized = self.normalize_username(username)
        return normalized in [u.lower() for u in self.pricing_users]

    def load_memory_data(self) -> Optional[List[Dict[str, Any]]]:
        """加载内存数据"""
        try:
            if not self.memory_file_path.exists():
                logger.warning(f"文件 {self.memory_file_path} 不存在")
                return None

            if self.memory_file_path.stat().st_size == 0:
                logger.warning(f"记忆文件 {self.memory_file_path} 为空")
                return None

            with open(self.memory_file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    return None

                data = json.loads(content)
                return data
        except json.JSONDecodeError as e:
            logger.error(f"memory_update.json JSON解析错误: {e}")
            return None
        except (IOError, OSError) as e:
            logger.error(f"读取 memory_update.json 文件时发生IO错误: {e}")
            return None
        except Exception as e:
            logger.error(f"读取 memory_update.json 文件时发生错误: {e}")
            return None

    def save_memory_data(self, data: List[Dict[str, Any]]) -> bool:
        """保存内存数据"""
        try:
            self.memory_file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(self.memory_file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except (IOError, OSError) as e:
            logger.error(f"保存 memory_update.json 文件时发生IO错误: {e}")
            return False
        except Exception as e:
            logger.error(f"保存 memory_update.json 文件时发生错误: {e}")
            return False

    def update_pricing_info(self, price: str, user: str, timestamp: str) -> bool:
        """
        更新定价信息
        :param price: 价格
        :param user: 用户
        :param timestamp: 时间戳
        :return: 是否成功
        """
        try:
            memory_data = self.load_memory_data()

            if memory_data is None:
                logger.warning("无法加载记忆文件，跳过定价信息更新")
                return False

            if isinstance(memory_data, list):
                if len(memory_data) > 0:
                    latest_record = memory_data[-1]

                    if "pricing_info" not in latest_record:
                        latest_record["pricing_info"] = {}

                    latest_record["pricing_info"]["suggest_price"] = price
                    latest_record["pricing_info"]["currency"] = "CNY"
                    latest_record["pricing_info"]["suggest_user"] = user
                    latest_record["pricing_info"]["suggest_time"] = timestamp

                    logger.info("准备更新数组中最新记录的定价信息")
                else:
                    logger.warning("记忆文件数组为空，无法更新定价信息")
                    return False

            elif isinstance(memory_data, dict):
                if "pricing_info" not in memory_data:
                    memory_data["pricing_info"] = {}

                memory_data["pricing_info"]["suggest_price"] = price
                memory_data["pricing_info"]["currency"] = "CNY"
                memory_data["pricing_info"]["suggest_user"] = user
                memory_data["pricing_info"]["suggest_time"] = timestamp

                logger.info("准备更新对象格式的定价信息")
            else:
                logger.warning("记忆文件格式不正确，无法更新定价信息")
                return False

            if self.save_memory_data(memory_data):
                logger.info(f"成功更新定价信息: 价格={price}, 用户={user}, 时间={timestamp}")
                return True
            else:
                logger.warning("保存定价信息失败")
                return False

        except Exception as e:
            logger.error(f"更新定价信息时发生错误: {e}")
            return False

    def load_chat_data(self) -> List[Dict[str, Any]]:
        """加载聊天数据"""
        try:
            if not self.json_file_path.exists():
                logger.warning(f"文件 {self.json_file_path} 不存在")
                return []

            if self.json_file_path.stat().st_size == 0:
                logger.warning(f"聊天文件 {self.json_file_path} 为空，等待数据写入...")
                return []

            with open(self.json_file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()

                if not content:
                    logger.warning(f"聊天文件 {self.json_file_path} 内容为空，等待数据写入...")
                    return []

                data = json.loads(content)
                if isinstance(data, list):
                    return data
                else:
                    logger.error("JSON文件格式错误，应该是数组格式")
                    return []

        except json.JSONDecodeError as e:
            logger.error(f"聊天文件JSON解析错误: {e}")
            logger.warning("文件内容可能格式不正确，等待有效数据...")
            return []
        except (IOError, OSError) as e:
            logger.error(f"读取聊天文件时发生IO错误: {e}")
            return []
        except Exception as e:
            logger.error(f"读取聊天文件时发生错误: {e}")
            return []

    def check_file_modified(self) -> bool:
        """检查文件是否被修改"""
        try:
            if not self.json_file_path.exists():
                return False

            current_modified_time = self.json_file_path.stat().st_mtime
            if current_modified_time > self.last_modified_time:
                self.last_modified_time = current_modified_time
                return True
            return False
        except Exception as e:
            logger.error(f"检查文件修改时间时发生错误: {e}")
            return False

    def find_approval_message(self, chat_data: List[Dict[str, Any]]) -> tuple:
        """查找审批消息"""
        sorted_data = sorted(chat_data, key=lambda x: x.get('timestamp_unix', 0))

        for i, message in enumerate(sorted_data):
            if message.get('timestamp_unix', 0) <= self.last_processed_timestamp:
                continue

            from_user = message.get('from_user', '')
            content = message.get('content', '').strip()

            if (self.is_approval_user(from_user) and content == '同意'):
                logger.info(f"发现同意消息: 用户={from_user}, 内容={content}, 时间={message.get('timestamp')}")

                application_message = self.find_previous_application(sorted_data, i)

                if application_message:
                    return message, application_message
                else:
                    logger.warning("未找到对应的申请消息")

        return None, None

    def find_numeric_response(self, chat_data: List[Dict[str, Any]]) -> tuple:
        """查找数字回复"""
        sorted_data = sorted(chat_data, key=lambda x: x.get('timestamp_unix', 0))

        for i, message in enumerate(sorted_data):
            if message.get('timestamp_unix', 0) <= self.last_processed_timestamp:
                continue

            from_user = message.get('from_user', '')
            content = message.get('content', '').strip()

            if (self.is_pricing_user(from_user) and content.isdigit()):
                logger.info(f"检测到 {from_user} 发送的纯数字回复: {content}")

                pricing_message = self.find_previous_pricing_request(sorted_data, i)

                if pricing_message:
                    logger.info("找到匹配的询价消息，准备更新定价信息")

                    self.update_pricing_info(
                        price=content,
                        user=from_user,
                        timestamp=message.get('timestamp', '')
                    )

                    return message, pricing_message
                else:
                    logger.warning("未找到对应的询价消息")

        return None, None

    def find_previous_pricing_request(self, sorted_data: List[Dict[str, Any]], response_index: int) -> Optional[Dict[str, Any]]:
        """查找之前的询价消息"""
        for i in range(response_index - 1, -1, -1):
            message = sorted_data[i]
            content = message.get('content', '')

            pricing_keywords = ['价格', '多少钱', '报价', '费用', '成本', '价格信息', '采购价格']
            if any(keyword in content for keyword in pricing_keywords):
                logger.info(f"找到对应的询价消息: 时间戳 {message.get('timestamp')}")
                return message

        return None

    def find_previous_application(self, sorted_data: List[Dict[str, Any]], approval_index: int) -> Optional[Dict[str, Any]]:
        """查找之前的申请消息"""
        for i in range(approval_index - 1, -1, -1):
            message = sorted_data[i]
            content = message.get('content', '')

            application_keywords = ['申请', '采购', '升级', '申请编号']
            if any(keyword in content for keyword in application_keywords):
                logger.info(f"找到对应的申请消息: 时间戳 {message.get('timestamp')}")
                return message

        return None

    def extract_application_summary(self, application_content: str) -> str:
        """提取申请摘要"""
        lines = application_content.split('\n')
        summary_parts = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if any(keyword in line for keyword in ['申请编号', '申请人', '申请时间', '预估价格', '升级理由']):
                summary_parts.append(line)
            elif line.startswith('-') and '申请' in line:
                summary_parts.append(line)
            if len(summary_parts) >= 6:
                break

        return '\n'.join(summary_parts) if summary_parts else application_content[:200] + '...'

    def format_notification_message(self, approval_msg: Dict[str, Any], application_msg: Dict[str, Any]) -> str:
        """格式化通知消息"""
        application_summary = self.extract_application_summary(application_msg.get('content', ''))

        message = f"""申请审批通知

审批结果: {approval_msg.get('content', '')}
审批人: {approval_msg.get('from_user', '')}
审批时间: {approval_msg.get('timestamp', '')}

申请摘要:
{application_summary}

通知时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"""

        return message

    def format_pricing_notification_message(self, numeric_msg: Dict[str, Any], pricing_msg: Dict[str, Any]) -> str:
        """格式化定价通知消息"""
        message = f"""定价回复通知

回复价格: {numeric_msg.get('content', '')} CNY
回复人: {numeric_msg.get('from_user', '')}
回复时间: {numeric_msg.get('timestamp', '')}

原始询价:
{pricing_msg.get('content', '')[:200]}...

定价信息已更新到系统记忆
通知时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"""

        return message

    def send_notification_to_user(self, user: str, notification_content: str) -> None:
        """向单个用户发送通知"""
        try:
            params = {
                'to_user': user,
                'content': notification_content,
                'source': 'monitor_notification'
            }

            logger.info(f"向 {user} 发送通知消息")
            result = wechat_notification_service(params)

            if result.get('success'):
                logger.info(f"向 {user} 发送通知消息成功")
            else:
                logger.warning(f"向 {user} 发送通知消息失败: {result.get('message')}")

        except Exception as e:
            logger.error(f"向 {user} 发送通知时发生异常: {e}")

    def send_notification(self, primary_msg: Dict[str, Any], related_msg: Dict[str, Any], notification_type: str = "approval") -> None:
        """发送通知"""
        if notification_type == "approval":
            notification_content = self.format_notification_message(primary_msg, related_msg)
        else:
            notification_content = self.format_pricing_notification_message(primary_msg, related_msg)

        logger.info(f"开始发送{notification_type}通知消息...")

        for user in self.notification_recipients:
            logger.info(f"发送给 {user}")
            self.send_notification_to_user(user, notification_content)

            if user != self.notification_recipients[-1]:
                time.sleep(2)

        if notification_type == "approval":
            logger.info("开始发送完整申请内容...")
            full_content = f"完整申请内容:\n\n{related_msg.get('content', '')}"

            for user in self.notification_recipients:
                logger.info(f"发送完整内容给 {user}")
                time.sleep(1)

                params = {
                    'to_user': user,
                    'content': full_content,
                    'source': 'monitor_notification'
                }

                logger.info(f"向 {user} 发送完整内容")
                result = wechat_notification_service(params)

                if result.get('success'):
                    logger.info(f"向 {user} 发送完整内容成功")
                else:
                    logger.warning(f"向 {user} 发送完整内容失败: {result.get('message')}")

                if user != self.notification_recipients[-1]:
                    time.sleep(2)

    def update_last_processed_timestamp(self, chat_data: List[Dict[str, Any]]) -> None:
        """更新最后处理的时间戳"""
        if chat_data:
            max_timestamp = max(msg.get('timestamp_unix', 0) for msg in chat_data)
            self.last_processed_timestamp = max_timestamp

    def check_memory_conditions(self) -> None:
        """检查内存条件"""
        try:
            current_time = time.time()
            if current_time - self.last_memory_check < self.memory_check_interval:
                return

            self.last_memory_check = current_time
            logger.info("执行内存条件检查...")

            response = self.mcp_client.call_service("service_013_memory_apply_notice")
            if response.get('success'):
                logger.info("内存申请通知检查完成")
            else:
                logger.warning(f"内存申请通知检查失败: {response.get('error')}")

            response = self.mcp_client.call_service("service_015_memory_resolved_notice")
            if response.get('success'):
                logger.info("内存解决通知检查完成")
            else:
                logger.warning(f"内存解决通知检查失败: {response.get('error')}")

        except Exception as e:
            logger.error(f"内存条件检查异常: {e}")

    def start_monitoring(self) -> None:
        """开始监控"""
        logger.info(f"开始监控文件: {self.json_file_path}")
        logger.info(f"记忆文件路径: {self.memory_file_path}")
        logger.info(f"检查间隔: {self.check_interval}秒")
        logger.info(f"审批用户: {self.approval_users}")
        logger.info(f"定价用户: {self.pricing_users}")
        logger.info(f"通知接收者: {self.notification_recipients}")

        initial_data = self.load_chat_data()
        self.update_last_processed_timestamp(initial_data)
        logger.info(f"初始化完成，最后处理时间戳: {self.last_processed_timestamp}")

        while True:
            try:
                if self.check_file_modified():
                    logger.info(f"检测到文件变化: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

                    chat_data = self.load_chat_data()

                    if chat_data:
                        approval_msg, application_msg = self.find_approval_message(chat_data)

                        if approval_msg and application_msg:
                            logger.info("发现符合条件的审批消息")
                            self.send_notification(approval_msg, application_msg, "approval")

                        numeric_msg, pricing_msg = self.find_numeric_response(chat_data)

                        if numeric_msg and pricing_msg:
                            logger.info("发现符合条件的定价回复")
                            self.send_notification(numeric_msg, pricing_msg, "pricing")

                        self.update_last_processed_timestamp(chat_data)

                self.check_memory_conditions()

                time.sleep(self.check_interval)

            except KeyboardInterrupt:
                logger.info("监控已停止")
                break
            except Exception as e:
                logger.error(f"监控过程中发生错误: {e}")
                time.sleep(self.check_interval)


def main():
    """主函数"""
    logger.info("企业微信聊天监控服务启动")
    logger.info("监控条件:")
    logger.info("- 审批监控: 发送特定用户发送 '同意'")
    logger.info("- 定价监控: 发送特定用户发送纯数字")
    logger.info(f"- 通知接收者: {', '.join(['hei', 'llm-aitachi'])}")
    logger.info("- 内存条件检查: 每30秒检查一次价格询问、申请通知、解决通知")

    monitor = ChatMonitor(check_interval=2)
    monitor.start_monitoring()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业微信客户端公共模块
提供统一的企业微信消息发送功能，支持Token缓存和重试
"""
import json
import time
import hashlib
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timedelta
from pathlib import Path
import logging
import requests

from config.settings import WeChatConfig
from utils.exceptions import (
    WeChatError,
    WeChatAuthenticationError,
    WeChatTokenError,
    WeChatMessageError,
    WeChatConfigurationError
)

logger = logging.getLogger(__name__)


class WeChatClient:
    """
    统一的企业微信客户端
    支持Token缓存、消息重试、去重等功能
    """

    # 类级别的Token缓存
    _token_cache: Dict[str, Dict[str, Any]] = {}
    _message_ids: set = set()  # 用于消息去重

    def __init__(
        self,
        corp_id: str = None,
        corp_secret: str = None,
        agent_id: str = None,
        token: str = None,
        encoding_aes_key: str = None
    ):
        """
        初始化企业微信客户端
        :param corp_id: 企业微信CorpID
        :param corp_secret: 企业微信CorpSecret
        :param agent_id: 企业微信应用AgentID
        :param token: 回调验证Token
        :param encoding_aes_key: 消息加密密钥
        """
        self.corp_id = corp_id or WeChatConfig.CORP_ID
        self.corp_secret = corp_secret or WeChatConfig.CORP_SECRET
        self.agent_id = agent_id or WeChatConfig.AGENT_ID
        self.token = token or WeChatConfig.TOKEN
        self.encoding_aes_key = encoding_aes_key or WeChatConfig.ENCODING_AES_KEY

        self.api_base_url = WeChatConfig.API_BASE_URL
        self._validate_config()

        # 缓存键
        self._cache_key = f"{self.corp_id}_{self.agent_id}"

    def _validate_config(self) -> None:
        """验证配置完整性"""
        if not all([self.corp_id, self.corp_secret, self.agent_id]):
            missing = []
            if not self.corp_id:
                missing.append('corp_id')
            if not self.corp_secret:
                missing.append('corp_secret')
            if not self.agent_id:
                missing.append('agent_id')
            raise WeChatConfigurationError(', '.join(missing))

    def _get_cached_token(self) -> Optional[str]:
        """从缓存获取Token"""
        if self._cache_key in self._token_cache:
            cache_entry = self._token_cache[self._cache_key]
            if datetime.now() < cache_entry['expires_at']:
                logger.debug("使用缓存的Access Token")
                return cache_entry['token']
            else:
                # Token过期，清除缓存
                del self._token_cache[self._cache_key]
        return None

    def _set_cached_token(self, token: str, expires_in: int = 7200) -> None:
        """缓存Token"""
        # 提前5分钟过期，确保安全边界
        expires_at = datetime.now() + timedelta(seconds=expires_in - 300)
        self._token_cache[self._cache_key] = {
            'token': token,
            'expires_at': expires_at,
            'cached_at': datetime.now()
        }
        logger.info(f"Access Token已缓存，将在 {expires_at.strftime('%Y-%m-%d %H:%M:%S')} 过期")

    def get_access_token(self, force_refresh: bool = False) -> str:
        """
        获取Access Token
        :param force_refresh: 是否强制刷新
        :return: Access Token
        :raises WeChatTokenError: 获取失败时抛出
        """
        # 尝试从缓存获取
        if not force_refresh:
            cached_token = self._get_cached_token()
            if cached_token:
                return cached_token

        # 从API获取新Token
        url = f"{self.api_base_url}/gettoken"
        params = {
            'corpid': self.corp_id,
            'corpsecret': self.corp_secret
        }

        try:
            logger.debug("从企业微信API获取Access Token")
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()

            result = response.json()

            if result.get('errcode') == 0:
                access_token = result.get('access_token')
                expires_in = result.get('expires_in', 7200)

                # 缓存Token
                self._set_cached_token(access_token, expires_in)

                return access_token
            else:
                error_msg = result.get('errmsg', '未知错误')
                error_code = result.get('errcode')
                raise WeChatTokenError(error_code, error_msg)

        except requests.RequestException as e:
            raise WeChatTokenError(details=f"网络请求失败: {str(e)}")

    def send_text_message(
        self,
        to_user: Union[str, List[str]],
        content: str,
        safe: int = 0,
        retry_count: int = None
    ) -> Dict[str, Any]:
        """
        发送文本消息
        :param to_user: 接收用户，可以是单个用户或用户列表
        :param content: 消息内容
        :param safe: 是否为保密消息 (0=否, 1=是)
        :param retry_count: 重试次数，默认使用配置值
        :return: 发送结果字典
        """
        retry_count = retry_count or WeChatConfig.MESSAGE_RETRY_COUNT

        # 处理用户列表
        if isinstance(to_user, list):
            to_user_str = '|'.join(to_user)
        else:
            to_user_str = to_user

        access_token = self.get_access_token()
        url = f"{self.api_base_url}/message/send?access_token={access_token}"

        data = {
            'touser': to_user_str,
            'msgtype': 'text',
            'agentid': int(self.agent_id),
            'text': {
                'content': content
            },
            'safe': safe
        }

        # 重试逻辑
        last_error = None
        for attempt in range(retry_count):
            try:
                logger.debug(f"发送消息到 {to_user_str} (尝试 {attempt + 1}/{retry_count})")

                response = requests.post(
                    url,
                    data=json.dumps(data, ensure_ascii=False),
                    headers={'Content-Type': 'application/json'},
                    timeout=10
                )
                response.raise_for_status()

                result = response.json()

                if result.get('errcode') == 0:
                    logger.info(f"消息发送成功: {to_user_str}")
                    return {
                        'success': True,
                        'to_user': to_user_str,
                        'message_id': result.get('msgid'),
                        'invalid_user': result.get('invaliduser', ''),
                        'invalid_party': result.get('invalidpart', ''),
                        'invalid_tag': result.get('invalidtag', ''),
                        'response': result
                    }
                else:
                    error_code = result.get('errcode')
                    error_msg = result.get('errmsg')

                    # Token过期，强制刷新后重试
                    if error_code in [40014, 42001] and attempt < retry_count - 1:
                        logger.warning(f"Access Token过期 (错误码: {error_code})，刷新后重试")
                        self.get_access_token(force_refresh=True)
                        time.sleep(WeChatConfig.MESSAGE_RETRY_DELAY)
                        continue

                    last_error = WeChatMessageError(to_user_str, error_code, error_msg)
                    logger.error(f"发送消息失败: {error_msg} (错误码: {error_code})")

            except requests.RequestException as e:
                last_error = WeChatMessageError(to_user_str, details=f"网络请求失败: {str(e)}")
                logger.error(f"发送消息网络错误: {e}")

            # 重试前等待
            if attempt < retry_count - 1:
                time.sleep(WeChatConfig.MESSAGE_RETRY_DELAY)

        # 所有重试都失败
        return {
            'success': False,
            'to_user': to_user_str,
            'error': str(last_error) if last_error else '未知错误'
        }

    def send_markdown_message(
        self,
        to_user: Union[str, List[str]],
        content: str,
        retry_count: int = None
    ) -> Dict[str, Any]:
        """
        发送Markdown消息
        :param to_user: 接收用户
        :param content: Markdown格式内容
        :param retry_count: 重试次数
        :return: 发送结果字典
        """
        retry_count = retry_count or WeChatConfig.MESSAGE_RETRY_COUNT

        if isinstance(to_user, list):
            to_user_str = '|'.join(to_user)
        else:
            to_user_str = to_user

        access_token = self.get_access_token()
        url = f"{self.api_base_url}/message/send?access_token={access_token}"

        data = {
            'touser': to_user_str,
            'msgtype': 'markdown',
            'agentid': int(self.agent_id),
            'markdown': {
                'content': content
            }
        }

        for attempt in range(retry_count):
            try:
                response = requests.post(
                    url,
                    data=json.dumps(data, ensure_ascii=False),
                    headers={'Content-Type': 'application/json'},
                    timeout=10
                )
                response.raise_for_status()

                result = response.json()

                if result.get('errcode') == 0:
                    return {
                        'success': True,
                        'to_user': to_user_str,
                        'response': result
                    }
                else:
                    error_code = result.get('errcode')
                    if error_code in [40014, 42001] and attempt < retry_count - 1:
                        self.get_access_token(force_refresh=True)
                        time.sleep(WeChatConfig.MESSAGE_RETRY_DELAY)
                        continue

            except requests.RequestException:
                if attempt < retry_count - 1:
                    time.sleep(WeChatConfig.MESSAGE_RETRY_DELAY)

        return {'success': False, 'to_user': to_user_str}

    def verify_signature(
        self,
        msg_signature: str,
        timestamp: str,
        nonce: str,
        echostr: str = None,
        encrypted_msg: str = None
    ) -> bool:
        """
        验证企业微信签名
        :param msg_signature: 签名
        :param timestamp: 时间戳
        :param nonce: 随机字符串
        :param echostr: 回显字符串 (URL验证时使用)
        :param encrypted_msg: 加密消息 (消息接收时使用)
        :return: 签名是否有效
        """
        if not self.token:
            logger.warning("Token未配置，跳过签名验证")
            return True

        # 按字典序排序参数
        data = [self.token, timestamp, nonce]
        if echostr:
            data.append(echostr)
        elif encrypted_msg:
            data.append(encrypted_msg)

        data.sort()
        data_str = ''.join(data)

        # 计算SHA1签名
        signature = hashlib.sha1(data_str.encode('utf-8')).hexdigest()

        is_valid = signature == msg_signature

        if not is_valid:
            logger.warning(f"签名验证失败: 期望 {signature}, 实际 {msg_signature}")

        return is_valid

    def decrypt_message(self, encrypted_msg: str) -> Optional[str]:
        """
        解密企业微信消息
        :param encrypted_msg: 加密的消息字符串
        :return: 解密后的XML字符串
        """
        try:
            from Crypto.Cipher import AES
            import base64
            import struct

            if not self.encoding_aes_key:
                logger.warning("EncodingAESKey未配置，无法解密消息")
                return None

            # Base64解码
            ciphertext = base64.b64decode(encrypted_msg)

            # 解密密钥
            key = base64.b64decode(self.encoding_aes_key + '=')
            iv = key[:16]

            # AES解密
            cipher = AES.new(key, AES.MODE_CBC, iv)
            decrypted = cipher.decrypt(ciphertext)

            # 去除补位
            pad = decrypted[-1]
            if isinstance(pad, str):
                pad = ord(pad)
            plaintext = decrypted[:-pad]

            # 提取消息内容 (跳过16字节随机字符串)
            content = plaintext[16:]
            msg_len = struct.unpack('>I', content[:4])[0]
            xml_content = content[4:4 + msg_len]
            from_corp_id = content[4 + msg_len:]

            # 验证企业ID
            if from_corp_id.decode('utf-8') != self.corp_id:
                logger.warning(f"CorpID不匹配: 期望 {self.corp_id}, 实际 {from_corp_id.decode('utf-8')}")
                return None

            return xml_content.decode('utf-8')

        except Exception as e:
            logger.error(f"解密消息失败: {e}")
            return None

    def is_duplicate_message(self, msg_id: str) -> bool:
        """
        检查是否为重复消息
        :param msg_id: 消息ID
        :return: 是否重复
        """
        if msg_id in self._message_ids:
            logger.debug(f"检测到重复消息: {msg_id}")
            return True

        # 添加到已处理消息集合（保留最近10000条）
        self._message_ids.add(msg_id)
        if len(self._message_ids) > 10000:
            # 移除最旧的一半
            old_messages = list(self._message_ids)[:5000]
            self._message_ids.difference_update(old_messages)

        return False

    @classmethod
    def clear_token_cache(cls) -> None:
        """清除Token缓存"""
        cls._token_cache.clear()
        logger.info("Token缓存已清除")

    @classmethod
    def clear_message_cache(cls) -> None:
        """清除消息ID缓存"""
        cls._message_ids.clear()
        logger.info("消息ID缓存已清除")


def get_wechat_client() -> WeChatClient:
    """
    获取配置的企业微信客户端实例
    :return: WeChatClient实例
    """
    return WeChatClient()


def send_notification(
    to_user: Union[str, List[str]],
    content: str,
    subject: str = None
) -> Dict[str, Any]:
    """
    发送通知消息的便捷函数
    :param to_user: 接收用户
    :param content: 消息内容
    :param subject: 消息主题（可选，会添加到内容前）
    :return: 发送结果
    """
    if subject:
        content = f"【{subject}】\n\n{content}"

    client = get_wechat_client()
    return client.send_text_message(to_user, content)


def send_error_notification(
    to_user: Union[str, List[str]],
    error: Exception,
    context: str = ""
) -> Dict[str, Any]:
    """
    发送错误通知
    :param to_user: 接收用户
    :param error: 异常对象
    :param context: 错误上下文
    :return: 发送结果
    """
    content = f"错误报告\n"
    if context:
        content += f"位置: {context}\n"
    content += f"类型: {type(error).__name__}\n"
    content += f"消息: {str(error)}\n"
    content += f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    return send_notification(to_user, content, "系统错误")


if __name__ == '__main__':
    # 测试代码
    logging.basicConfig(level=logging.DEBUG)

    try:
        client = get_wechat_client()

        # 测试获取Token
        token = client.get_access_token()
        print(f"获取Token成功: {token[:20]}...")

        # 测试发送消息
        result = client.send_text_message(
            to_user=WeChatConfig.NOTIFY_USERS[0],
            content="这是一条测试消息"
        )
        print(f"发送结果: {result}")

    except WeChatConfigurationError as e:
        print(f"配置错误: {e.message}")
    except WeChatTokenError as e:
        print(f"获取Token失败: {e.message}")
    except Exception as e:
        print(f"测试失败: {e}")

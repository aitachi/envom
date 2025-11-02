# -*- coding: utf-8 -*-
# Author: Aitachi
# Contact: 44158892@qq.com
"""
企业微信消息加解密处理工具 - 增强版
增加了请求信息存储和解密信息存储功能
"""
import base64
from datetime import datetime
import struct
import time
import os
import json
from Crypto.Cipher import AES
from flask import Flask, request, jsonify
import xml.etree.ElementTree as ET


class WorkWeixinCrypt:
    """企业微信消息加解密类"""

    def __init__(self, token=None, encoding_aes_key=None, corp_id=None):
        """
        初始化
        :param token: 企业微信设置的Token
        :param encoding_aes_key: 企业微信设置的EncodingAESKey
        :param corp_id: 企业微信的CorpID
        """
        self.token = token or "111222"
        self.encoding_aes_key = base64.b64decode(
            (encoding_aes_key or "1112222") + "=")
        self.corp_id = corp_id or "ww111222"
        self.iv = self.encoding_aes_key[:16]  # 初始向量

    def decrypt_message(self, encrypted_msg):
        """
        解密企业微信消息
        :param encrypted_msg: 加密的消息字符串
        :return: 解密后的XML字符串
        """
        if not encrypted_msg:
            return ""

        try:
            # Base64解码
            ciphertext = base64.b64decode(encrypted_msg)

            # AES解密
            cipher = AES.new(self.encoding_aes_key, AES.MODE_CBC, self.iv)
            decrypted = cipher.decrypt(ciphertext)

            # 去除补位
            plaintext = self._remove_padding(decrypted)

            # 验证消息长度
            if len(plaintext) < 16:
                raise ValueError("Invalid message length")

            # 提取消息内容
            content = plaintext[16:]  # 去除16字节随机字符串
            xml_len = struct.unpack(">I", content[:4])[0]  # 大端序读取长度
            xml_content = content[4:4 + xml_len]  # 获取XML内容
            from_corp_id = content[4 + xml_len:]  # 获取企业ID

            # 验证企业ID
            if from_corp_id.decode('utf-8') != self.corp_id:
                raise ValueError("CorpID mismatch")

            return xml_content.decode('utf-8')

        except Exception as e:
            print(f"解密失败: {str(e)}")
            return ""

    def _remove_padding(self, text):
        """去除PKCS#7补位"""
        pad = text[-1]
        if pad < 1 or pad > 32:
            pad = 0
        return text[:-pad]

    def verify_url(self, msg_signature, timestamp, nonce, echostr):
        """
        验证URL有效性（用于首次配置）
        :return: 成功返回解密后的echostr，失败返回空字符串
        """
        # 实际开发中需要验证签名，此处简化处理
        return self.decrypt_message(echostr)


# Flask 应用示例
app = Flask(__name__)

# 初始化加解密工具
crypt = WorkWeixinCrypt()


def save_to_file(filename, content):
    """将内容保存到文件"""
    try:
        # 确保logs目录存在
        if not os.path.exists('logs'):
            os.makedirs('logs')

        # 写入文件
        with open(f'logs/{filename}', 'a', encoding='utf-8') as f:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            f.write(f"\n\n===== {timestamp} =====\n")
            f.write(content)
    except Exception as e:
        print(f"保存文件失败: {str(e)}")


def save_to_chat_json(chat_data):
    """将聊天记录保存到chat.json文件"""
    try:
        chat_file = 'chat.json'

        # 读取现有数据
        if os.path.exists(chat_file):
            with open(chat_file, 'r', encoding='utf-8') as f:
                try:
                    existing_data = json.load(f)
                except json.JSONDecodeError:
                    existing_data = []
        else:
            existing_data = []

        # 添加新的聊天记录
        existing_data.append(chat_data)

        # 写入文件
        with open(chat_file, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, ensure_ascii=False, indent=2)

        print(f"聊天记录已保存到 {chat_file}")

    except Exception as e:
        print(f"保存聊天记录到chat.json失败: {str(e)}")
        save_to_file('error.log', f"保存聊天记录失败: {str(e)}")


@app.route('/envom/maintain', methods=['GET', 'POST'])
def callback():
    """企业微信回调接口"""
    if request.method == 'GET':
        # URL验证
        msg_signature = request.args.get('msg_signature', '')
        timestamp = request.args.get('timestamp', '')
        nonce = request.args.get('nonce', '')
        echostr = request.args.get('echostr', '')

        # 记录请求信息
        request_info = f"GET 请求参数:\nmsg_signature: {msg_signature}\ntimestamp: {timestamp}\nnonce: {nonce}\nechostr: {echostr}"
        save_to_file('request.log', request_info)

        # 验证URL并返回echostr
        decrypted_echostr = crypt.verify_url(msg_signature, timestamp, nonce, echostr)

        # 记录解密结果
        if decrypted_echostr:
            save_to_file('decrypted.log', f"解密后的echostr:\n{decrypted_echostr}")
        else:
            save_to_file('decrypted.log', "echostr解密失败")

        return decrypted_echostr

    elif request.method == 'POST':
        # 处理消息
        encrypted_msg = request.data.decode('utf-8')

        # 记录请求信息
        request_info = f"POST 请求数据:\n{encrypted_msg}"
        save_to_file('request.log', request_info)

        try:
            root = ET.fromstring(encrypted_msg)

            # 查找Encrypt标签
            encrypt_element = root.find('Encrypt')

            if encrypt_element is not None:
                encrypt_data = encrypt_element.text
                save_to_file('request.log', encrypt_data)
                # 解密消息
                decrypted_xml = crypt.decrypt_message(encrypt_data)

                # 记录解密结果
                if decrypted_xml:
                    save_to_file('decrypted.log', f"解密后的XML:\n{decrypted_xml}")

                    # 解析XML
                    xml_root = ET.fromstring(decrypted_xml)
                    to_user = xml_root.find('ToUserName').text if xml_root.find('ToUserName') is not None else ''
                    from_user = xml_root.find('FromUserName').text if xml_root.find('FromUserName') is not None else ''
                    create_time = xml_root.find('CreateTime').text if xml_root.find('CreateTime') is not None else ''
                    msg_type = xml_root.find('MsgType').text if xml_root.find('MsgType') is not None else ''
                    content = xml_root.find('Content').text if xml_root.find('Content') is not None else ''
                    msg_id = xml_root.find('MsgId').text if xml_root.find('MsgId') is not None else ''
                    agent_id = xml_root.find('AgentID').text if xml_root.find('AgentID') is not None else ''

                    # 格式化时间戳
                    if create_time:
                        timestamp_unix = int(create_time)
                        timestamp_formatted = datetime.fromtimestamp(timestamp_unix).strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        timestamp_unix = int(time.time())
                        timestamp_formatted = datetime.fromtimestamp(timestamp_unix).strftime('%Y-%m-%d %H:%M:%S')

                    # 构建聊天记录数据
                    chat_data = {
                        "to_user": to_user,
                        "from_user": from_user,
                        "create_time": str(timestamp_unix),
                        "create_time_formatted": timestamp_formatted,
                        "msg_type": msg_type,
                        "content": content,
                        "msg_id": msg_id,
                        "agent_id": agent_id,
                        "timestamp": timestamp_formatted,
                        "timestamp_unix": timestamp_unix
                    }

                    # 只保存到chat.json，不发送消息
                    save_to_chat_json(chat_data)

                    # 记录处理成功的日志
                    print(f"已处理消息: 来自 {from_user} 的 {msg_type} 类型消息")

                else:
                    save_to_file('decrypted.log', "消息解密失败")
        except Exception as e:
            error_msg = f"处理POST请求时发生错误: {str(e)}"
            print(error_msg)
            save_to_file('error.log', error_msg)

        return "success"


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8003, debug=True)

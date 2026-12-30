import asyncio
import plistlib
import struct
import unittest
from unittest.mock import patch, AsyncMock
from homepilot.discovery import windows_mux_probe, discover

class DiscoveryTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_mux_framing_on_mock_server(self):
        async def handler(reader,writer):
            header=await reader.readexactly(16)
            size,version,kind,tag=struct.unpack("<IIII",header)
            request=plistlib.loads(await reader.readexactly(size-16))
            assert (version,kind,tag)==(1,8,1)
            assert request["MessageType"]=="ListDevices"
            data=plistlib.dumps({"DeviceList":[{"Properties":{"ConnectionType":"USB","SerialNumber":"synthetic"}},{"Properties":{"ConnectionType":"Network"}}]})
            writer.write(struct.pack("<IIII",len(data)+16,1,8,1)+data)
            await writer.drain();writer.close();await writer.wait_closed()
        testserver=await asyncio.start_server(handler,"127.0.0.1",0)
        real_open=asyncio.open_connection
        async def open_test(host,port):
            self.assertEqual((host,port),("127.0.0.1",27015))
            return await real_open("127.0.0.1",testserver.sockets[0].getsockname()[1])
        try:
            with patch("homepilot.discovery.asyncio.open_connection",side_effect=open_test):
                self.assertEqual(await windows_mux_probe(),["USB","Network"])
        finally:
            testserver.close()
            await testserver.wait_closed()

    async def test_summary_does_not_expose_identifiers(self):
        with patch("homepilot.discovery.platform.system",return_value="Windows"),patch("homepilot.discovery.windows_mux_probe",new_callable=AsyncMock,return_value=["USB","Network","USB"]):
            result=await discover()
        self.assertEqual(result["usb"],2)
        self.assertEqual(result["network"],1)
        self.assertTrue(result["ok"])
        self.assertNotIn("serial",result)

    async def test_service_unreachable(self):
        with patch("homepilot.discovery.platform.system",return_value="Windows"),patch("homepilot.discovery.windows_mux_probe",new_callable=AsyncMock,side_effect=ConnectionRefusedError()):
            result=await discover()
        self.assertFalse(result["ok"])
        self.assertEqual(result["error_type"],"ConnectionRefusedError")

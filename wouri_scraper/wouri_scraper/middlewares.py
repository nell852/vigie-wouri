# Define here the models for your spider middleware
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/spider-middleware.html

import asyncio
import logging

from scrapy import signals

# useful for handling different item types with a single interface
from itemadapter import ItemAdapter

log = logging.getLogger(__name__)


class RetryAfterMiddleware:
    """Sur 429 ou 503 : attend l'en-tête Retry-After (au moins 5 s s'il est
    absent, avec un délai croissant), puis rejoue la requête."""

    MAX_ESSAIS = 4
    DELAI_MIN_SANS_HEADER = 5.0

    async def process_response(self, request, response, spider=None):
        if response.status not in (429, 503):
            return response

        essais = request.meta.get("retry_after_essais", 0)
        if essais >= self.MAX_ESSAIS:
            log.error("Abandon de %s après %d essais (HTTP %s)",
                      request.url, essais, response.status)
            return response

        brut = response.headers.get("Retry-After", b"").decode().strip()
        try:
            delai = max(float(brut), 0.0)
        except ValueError:
            # En-tête absent (ou au format date) : 5 s minimum, doublé à chaque essai
            delai = self.DELAI_MIN_SANS_HEADER * (2 ** essais)

        log.warning("HTTP %s sur %s : attente de %.1f s (essai %d)",
                    response.status, request.url, delai, essais + 1)
        await asyncio.sleep(delai)

        nouvelle = request.replace(dont_filter=True)
        nouvelle.meta["retry_after_essais"] = essais + 1
        return nouvelle


class WouriScraperSpiderMiddleware:
    # Not all methods need to be defined. If a method is not defined,
    # scrapy acts as if the spider middleware does not modify the
    # passed objects.

    @classmethod
    def from_crawler(cls, crawler):
        # This method is used by Scrapy to create your spiders.
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_spider_input(self, response, spider):
        # Called for each response that goes through the spider
        # middleware and into the spider.

        # Should return None or raise an exception.
        return None

    def process_spider_output(self, response, result, spider):
        # Called with the results returned from the Spider, after
        # it has processed the response.

        # Must return an iterable of Request, or item objects.
        for i in result:
            yield i

    def process_spider_exception(self, response, exception, spider):
        # Called when a spider or process_spider_input() method
        # (from other spider middleware) raises an exception.

        # Should return either None or an iterable of Request or item objects.
        pass

    async def process_start(self, start):
        # Called with an async iterator over the spider start() method or the
        # matching method of an earlier spider middleware.
        async for item_or_request in start:
            yield item_or_request

    def spider_opened(self, spider):
        spider.logger.info("Spider opened: %s" % spider.name)


class WouriScraperDownloaderMiddleware:
    # Not all methods need to be defined. If a method is not defined,
    # scrapy acts as if the downloader middleware does not modify the
    # passed objects.

    @classmethod
    def from_crawler(cls, crawler):
        # This method is used by Scrapy to create your spiders.
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_request(self, request, spider):
        # Called for each request that goes through the downloader
        # middleware.

        # Must either:
        # - return None: continue processing this request
        # - or return a Response object
        # - or return a Request object
        # - or raise IgnoreRequest: process_exception() methods of
        #   installed downloader middleware will be called
        return None

    def process_response(self, request, response, spider):
        # Called with the response returned from the downloader.

        # Must either;
        # - return a Response object
        # - return a Request object
        # - or raise IgnoreRequest
        return response

    def process_exception(self, request, exception, spider):
        # Called when a download handler or a process_request()
        # (from other downloader middleware) raises an exception.

        # Must either:
        # - return None: continue processing this exception
        # - return a Response object: stops process_exception() chain
        # - return a Request object: stops process_exception() chain
        pass

    def spider_opened(self, spider):
        spider.logger.info("Spider opened: %s" % spider.name)
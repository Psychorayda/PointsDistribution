(() => {
  "use strict";

  const PAGE_SIZE = 50;

  const STATUS_OPTIONS = [
    { value: "all", label: "全部状态" },
    { value: "normal", label: "正常" },
    { value: "pending", label: "待审核异常" },
    { value: "cleared", label: "已排除异常" },
  ];

  const formatPrice = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number) ? String(value) : number.toFixed(2);
  };

  const formatSignedPrice = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    return `${number > 0 ? "+" : ""}${number.toFixed(2)}`;
  };

  const PRICE_RELATION_OPTIONS = [
    { value: "all", label: "全部价格关系" },
    { value: "inversion", label: "倒挂（流通<批发）" },
    { value: "premium", label: "溢价（流通>批发）" },
    { value: "flat", label: "持平（流通=批发）" },
    { value: "retail_below", label: "零售低于批发" },
  ];

  const formatPoints = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN");
  };

  const formatQty = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number)
      ? String(value)
      : number.toLocaleString("zh-CN", { maximumFractionDigits: 6 });
  };

  const formatSignedQty = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    const sign = number > 0 ? "+" : "";
    return (
      sign +
      number.toLocaleString("zh-CN", { maximumFractionDigits: 6 })
    );
  };

  const formatShare = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    return Number.isNaN(number) ? String(value) : `${number.toFixed(1)}%`;
  };

  const formatDeltaPct = (value) => {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    const number = Number(value);
    if (Number.isNaN(number)) {
      return String(value);
    }
    const sign = number > 0 ? "+" : "";
    return `${sign}${number.toFixed(1)}%`;
  };

  const formatText = (value) =>
    value === null || value === undefined || value === ""
      ? "—"
      : String(value);

  const MODULE_CONFIGS = {
    product: {
      key: "product",
      label: "商品信息",
      apiBase: "/api",
      uploadEndpoint: "/api/upload",
      queryEndpoint: (versionId) =>
        `/api/versions/${versionId}/products/query`,
      reviewEndpoint: (recordId) => `/api/products/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/versions/${versionId}/export`,
      searchPlaceholder: "搜索编码、名称、品牌或条码",
      uploadTitle: "上传商品数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个商品管理导出文件",
      minWidth: 1180,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "manufacturer",
          label: "全部厂家",
          optionKey: "manufacturers",
        },
        {
          key: "price_class",
          label: "全部价类",
          optionKey: "price_classes",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "col-rowno num",
          format: (value) => String(value),
        },
        {
          key: "code",
          label: "卷烟编码",
          sort: "code",
          className: "col-code mono",
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "col-name name-cell",
          format: formatText,
        },
        {
          key: "manufacturer",
          label: "厂家简称",
          sort: "manufacturer",
          className: "col-manufacturer",
          format: formatText,
        },
        {
          key: "brand",
          label: "品牌名称",
          sort: "brand",
          className: "col-brand",
          format: formatText,
        },
        {
          key: "pack_barcode",
          label: "包条形码",
          sort: "pack_barcode",
          className: "col-barcode mono",
          format: formatText,
        },
        {
          key: "carton_barcode",
          label: "条条形码",
          sort: "carton_barcode",
          className: "col-barcode mono",
          format: formatText,
        },
        {
          key: "transfer_price",
          label: "工商调拨价",
          sort: "transfer_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "wholesale_price",
          label: "统一批发价",
          sort: "wholesale_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "retail_price",
          label: "建议零售价",
          sort: "retail_price",
          className: "col-price num",
          format: formatPrice,
        },
        {
          key: "price_class",
          label: "卷烟价类",
          sort: "price_class",
          className: "col-class",
          type: "chip",
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部商品",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "厂家数量",
          value: summary.manufacturer_count,
          tone: "blue",
          hint: "去重统计",
        },
      ],
      detailFields: (item) => [
        { label: "卷烟编码", value: formatText(item.code), mono: true },
        { label: "卷烟价类", value: formatText(item.price_class) },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        { label: "厂家简称", value: formatText(item.manufacturer) },
        { label: "品牌名称", value: formatText(item.brand) },
        { label: "包条形码", value: formatText(item.pack_barcode), mono: true },
        {
          label: "条条形码",
          value: formatText(item.carton_barcode),
          mono: true,
        },
        { label: "工商调拨价", value: formatPrice(item.transfer_price) },
        { label: "统一批发价", value: formatPrice(item.wholesale_price) },
        { label: "建议零售价", value: formatPrice(item.retail_price) },
      ],
    },
    customer: {
      key: "customer",
      label: "客户积分",
      apiBase: "/api/customer",
      uploadEndpoint: "/api/customer/upload",
      queryEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/customer/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/customer/versions/${versionId}/export`,
      searchPlaceholder: "搜索客户编码、名称、区县或客户经理",
      uploadTitle: "上传客户积分",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个客户积分查询导出文件",
      minWidth: 1580,
      titleOf: (item) => item.customer_name || "未命名客户",
      subtitleOf: (item) =>
        `客户编码 ${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "district",
          label: "全部区县",
          optionKey: "districts",
        },
        {
          key: "tier_text",
          label: "全部档位",
          optionKey: "tiers",
        },
        {
          key: "business_type",
          label: "全部业态",
          optionKey: "business_types",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "num",
          width: 56,
          format: (value) => String(value),
        },
        {
          key: "customer_code",
          label: "客户编码",
          sort: "customer_code",
          className: "mono",
          width: 132,
          format: formatText,
        },
        {
          key: "customer_name",
          label: "客户名称",
          sort: "customer_name",
          className: "name-cell",
          width: 96,
          format: formatText,
        },
        {
          key: "district",
          label: "所属区县",
          sort: "district",
          width: 168,
          format: formatText,
        },
        {
          key: "market_dept",
          label: "市场部",
          sort: "market_dept",
          width: 140,
          format: formatText,
        },
        {
          key: "manager_name",
          label: "客户经理",
          sort: "manager_name",
          width: 96,
          format: formatText,
        },
        {
          key: "tier_text",
          label: "档位",
          sort: "tier_value",
          width: 82,
          format: formatText,
        },
        {
          key: "business_type",
          label: "业态",
          sort: "business_type",
          width: 104,
          format: formatText,
        },
        {
          key: "earned_points",
          label: "累计获得积分",
          sort: "earned_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "used_points",
          label: "累计使用积分",
          sort: "used_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "expired_points",
          label: "累计过期积分",
          sort: "expired_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "available_points",
          label: "当前可用积分",
          sort: "available_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "expiring_points",
          label: "即将过期积分",
          sort: "expiring_points",
          className: "num",
          width: 112,
          format: formatPoints,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部客户",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "区县数量",
          value: summary.district_count,
          tone: "blue",
          hint: `客户经理 ${summary.manager_count} 人`,
        },
      ],
      detailFields: (item) => [
        {
          label: "客户编码",
          value: formatText(item.customer_code),
          mono: true,
        },
        { label: "档位", value: formatText(item.tier_text) },
        { label: "客户名称", value: formatText(item.customer_name), wide: true },
        { label: "所属区县", value: formatText(item.district) },
        { label: "市场部", value: formatText(item.market_dept) },
        { label: "客户经理", value: formatText(item.manager_name) },
        { label: "业态", value: formatText(item.business_type) },
        { label: "累计获得积分", value: formatPoints(item.earned_points) },
        { label: "累计使用积分", value: formatPoints(item.used_points) },
        { label: "累计过期积分", value: formatPoints(item.expired_points) },
        { label: "当前可用积分", value: formatPoints(item.available_points) },
        { label: "即将过期积分", value: formatPoints(item.expiring_points) },
      ],
    },
    archive: {
      key: "archive",
      label: "客户档案",
      apiBase: "/api/archive",
      uploadEndpoint: "/api/archive/upload",
      queryEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/archive/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/archive/versions/${versionId}/export`,
      searchPlaceholder: "搜索许可证号、客户名称、编码或市场部",
      uploadTitle: "上传客户档案",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      emptyText: "请先上传一个客户档案维护导出文件",
      minWidth: 2600,
      titleOf: (item) =>
        item.customer_name || item.license_no || "未命名客户",
      subtitleOf: (item) =>
        `许可证号 ${item.license_no || "—"} · 客户编码 ` +
        `${item.customer_code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "market_dept",
          label: "全部市场部",
          optionKey: "market_depts",
        },
        {
          key: "business_type",
          label: "全部经营业态",
          optionKey: "business_types",
        },
        {
          key: "terminal_category",
          label: "全部终端类别",
          optionKey: "terminal_categories",
        },
        {
          key: "business_district",
          label: "全部商圈类型",
          optionKey: "business_districts",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "行号",
          sort: "row_no",
          className: "num",
          width: 56,
          format: (value) => String(value),
        },
        {
          key: "license_no",
          label: "许可证号",
          sort: "license_no",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "customer_name",
          label: "客户名称",
          sort: "customer_name",
          className: "name-cell",
          width: 92,
          format: formatText,
        },
        {
          key: "customer_code",
          label: "客户编码",
          sort: "customer_code",
          className: "mono",
          width: 132,
          format: formatText,
        },
        {
          key: "tier_text",
          label: "客户分档",
          sort: "tier_value",
          width: 84,
          format: formatText,
        },
        {
          key: "order_cycle",
          label: "订货周期",
          sort: "order_cycle",
          width: 78,
          format: formatText,
        },
        {
          key: "order_week",
          label: "订货周次",
          sort: "order_week",
          width: 72,
          format: formatText,
        },
        {
          key: "terminal_level",
          label: "终端层级大类",
          sort: "terminal_level",
          width: 108,
          format: formatText,
        },
        {
          key: "terminal_category",
          label: "终端类别",
          sort: "terminal_category",
          width: 116,
          format: formatText,
        },
        {
          key: "business_type",
          label: "经营业态",
          sort: "business_type",
          width: 96,
          format: formatText,
        },
        {
          key: "market_type",
          label: "市场类型",
          sort: "market_type",
          width: 76,
          format: formatText,
        },
        {
          key: "market_subtype",
          label: "市场类型细分",
          sort: "market_subtype",
          width: 100,
          format: formatText,
        },
        {
          key: "market_dept",
          label: "市场部",
          sort: "market_dept",
          width: 130,
          format: formatText,
        },
        {
          key: "business_status",
          label: "经营状态",
          sort: "business_status",
          width: 76,
          format: formatText,
        },
        {
          key: "is_cloud_pos",
          label: "是否云POS户",
          sort: "is_cloud_pos",
          width: 92,
          format: formatText,
        },
        {
          key: "business_district",
          label: "商圈类型",
          sort: "business_district",
          width: 92,
          format: formatText,
        },
        {
          key: "national_market_type",
          label: "(国)市场类型",
          width: 104,
          format: formatText,
        },
        {
          key: "national_urban_rural_code",
          label: "(国)城乡分类代码",
          width: 120,
          format: formatText,
        },
        {
          key: "national_business_type",
          label: "(国)业态类型",
          width: 100,
          format: formatText,
        },
        {
          key: "national_business_subtype",
          label: "(国标)业态细分",
          width: 120,
          format: formatText,
        },
        {
          key: "national_business_district",
          label: "(国)商圈类型",
          width: 104,
          format: formatText,
        },
        {
          key: "is_national_collection_point",
          label: "是否国家局信息采集点",
          width: 140,
          format: formatText,
        },
        {
          key: "gis_lng",
          label: "GIS经度",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "gis_lat",
          label: "GIS纬度",
          className: "mono",
          width: 120,
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 88,
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "总记录",
          value: summary.total_rows,
          tone: "",
          hint: "当前版本全部客户",
        },
        {
          label: "正常数据",
          value: summary.normal_rows,
          tone: "green",
          hint: "含已排除异常",
        },
        {
          label: "待审核异常",
          value: summary.pending_rows,
          tone: "red",
          hint: "需要人工确认",
        },
        {
          label: "已排除异常",
          value: summary.cleared_rows,
          tone: "gray",
          hint: "已确认无误",
        },
        {
          label: "市场部数量",
          value: summary.market_dept_count,
          tone: "blue",
          hint: `云POS ${summary.cloud_pos_count} 户`,
        },
      ],
      detailFields: (item) => [
        {
          label: "许可证号",
          value: formatText(item.license_no),
          mono: true,
        },
        {
          label: "客户编码",
          value: formatText(item.customer_code),
          mono: true,
        },
        {
          label: "客户名称",
          value: formatText(item.customer_name),
          wide: true,
        },
        { label: "客户分档", value: formatText(item.tier_text) },
        { label: "市场部", value: formatText(item.market_dept) },
        { label: "经营状态", value: formatText(item.business_status) },
        { label: "订货周期", value: formatText(item.order_cycle) },
        { label: "订货周次", value: formatText(item.order_week) },
        { label: "终端层级大类", value: formatText(item.terminal_level) },
        { label: "终端类别", value: formatText(item.terminal_category) },
        { label: "经营业态", value: formatText(item.business_type) },
        { label: "市场类型", value: formatText(item.market_type) },
        { label: "市场类型细分", value: formatText(item.market_subtype) },
        { label: "是否云POS户", value: formatText(item.is_cloud_pos) },
        { label: "商圈类型", value: formatText(item.business_district) },
        { label: "(国)市场类型", value: formatText(item.national_market_type) },
        {
          label: "(国)城乡分类代码",
          value: formatText(item.national_urban_rural_code),
        },
        { label: "(国)业态类型", value: formatText(item.national_business_type) },
        {
          label: "(国标)业态细分",
          value: formatText(item.national_business_subtype),
        },
        {
          label: "(国)商圈类型",
          value: formatText(item.national_business_district),
        },
        {
          label: "是否国家局信息采集点",
          value: formatText(item.is_national_collection_point),
          wide: true,
        },
        { label: "GIS经度", value: formatText(item.gis_lng), mono: true },
        { label: "GIS纬度", value: formatText(item.gis_lat), mono: true },
      ],
    },
    inventory: {
      key: "inventory",
      label: "商品库存",
      apiBase: "/api/inventory",
      uploadEndpoint: "/api/inventory/upload",
      queryEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/inventory/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/inventory/versions/${versionId}/export`,
      searchPlaceholder: "搜索卷烟编码或名称",
      uploadTitle: "上传库存数据",
      uploadHint: "点击选择或拖入 .xlsx 文件",
      uploadNote: "上传后需选择本次库存版本日期",
      emptyText: "请先上传一个库存查询导出文件",
      needsDate: true,
      history: true,
      minWidth: 1120,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `编码 ${item.code || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "序号",
          sort: "row_no",
          className: "num",
          width: 62,
          format: (value) => String(value),
        },
        {
          key: "code",
          label: "卷烟编码",
          sort: "code",
          className: "mono",
          width: 128,
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "name-cell",
          width: 250,
          format: formatText,
        },
        {
          key: "qty",
          label: "总可用数（箱）",
          sort: "qty",
          className: "num",
          width: 140,
          format: formatQty,
        },
        {
          key: "rank",
          label: "排名",
          sort: "rank",
          className: "num",
          width: 70,
          format: (value) => (value === null || value === undefined ? "—" : String(value)),
        },
        {
          key: "share_pct",
          label: "占比",
          sort: "share_pct",
          className: "num",
          width: 80,
          format: formatShare,
        },
        {
          key: "prev_qty",
          label: "上期库存",
          sort: "prev_qty",
          className: "num",
          width: 118,
          format: formatQty,
        },
        {
          key: "delta",
          label: "变化量",
          sort: "delta",
          className: "num",
          width: 118,
          type: "delta",
          format: (value, item) => {
            if (item.is_new) {
              return "新增";
            }
            if (!item.has_prev) {
              return "—";
            }
            return formatSignedQty(value);
          },
        },
        {
          key: "delta_pct",
          label: "变化率",
          sort: "delta_pct",
          className: "num",
          width: 96,
          type: "delta",
          format: (value, item) => {
            if (item.is_new) {
              return "—";
            }
            if (!item.has_prev) {
              return "—";
            }
            return formatDeltaPct(value);
          },
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
        },
      ],
      summaryCards: (summary) => {
        const hasPrev = Boolean(summary.prev_version_key);
        const delta = summary.delta_total;
        return [
          {
            label: "总库存（箱）",
            value: formatQty(summary.total_qty),
            tone: "blue",
            hint: "全部 SKU 可用库存合计",
          },
          {
            label: "SKU 数量",
            value: summary.sku_count ?? summary.total_rows,
            tone: "",
            hint: "有库存的商品数",
          },
          {
            label: "较上期净变化",
            value: hasPrev ? formatSignedQty(delta) : "—",
            tone: !hasPrev
              ? "gray"
              : delta > 0
                ? "red"
                : delta < 0
                  ? "green"
                  : "gray",
            hint: hasPrev
              ? `对比 ${formatVersion(summary.prev_version_key)}`
              : "暂无上期版本",
          },
          {
            label: "新增 SKU",
            value: hasPrev ? summary.new_sku_count : "—",
            tone: "blue",
            hint: "上期无、本期有",
          },
          {
            label: "断货 / 消失",
            value: hasPrev ? summary.removed_sku_count : "—",
            tone: "gray",
            hint: "上期有、本期无",
          },
        ];
      },
      detailFields: (item) => [
        { label: "卷烟编码", value: formatText(item.code), mono: true },
        {
          label: "总可用数（箱）",
          value: formatQty(item.qty),
        },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        {
          label: "当前排名",
          value:
            item.rank === null || item.rank === undefined
              ? "—"
              : `第 ${item.rank} 名`,
        },
        { label: "库存占比", value: formatShare(item.share_pct) },
        {
          label: "上期库存",
          value: item.has_prev
            ? item.is_new
              ? "上期无"
              : formatQty(item.prev_qty)
            : "暂无上期版本",
        },
        {
          label: "变化量（箱）",
          value: item.is_new
            ? "新增"
            : item.has_prev
              ? formatSignedQty(item.delta)
              : "—",
        },
        {
          label: "变化率",
          value:
            item.has_prev && !item.is_new
              ? formatDeltaPct(item.delta_pct)
              : "—",
        },
      ],
    },
    price: {
      key: "price",
      label: "采集价格",
      apiBase: "/api/price",
      uploadEndpoint: "/api/price/upload",
      inspectEndpoint: "/api/price/inspect",
      queryEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/records/query`,
      reviewEndpoint: (recordId) =>
        `/api/price/records/${recordId}/review`,
      exportEndpoint: (versionId) =>
        `/api/price/versions/${versionId}/export`,
      searchPlaceholder: "搜索卷烟名称、条码或工业企业",
      uploadTitle: "上传价格数据",
      uploadHint: "点击选择或拖入 .xls / .xlsx 文件",
      uploadNote: "校验通过后需确认价格归属月份",
      emptyText: "请先上传一个价格采集导出文件",
      fileExtensions: [".xls", ".xlsx"],
      needsMonth: true,
      history: true,
      historyKind: "price",
      minWidth: 1480,
      titleOf: (item) => item.name || "未命名商品",
      subtitleOf: (item) =>
        `条码 ${item.barcode || "—"} · 原表第 ${item.row_no} 行`,
      filters: [
        {
          key: "manufacturer",
          label: "全部工业企业",
          optionKey: "manufacturers",
        },
        {
          key: "price_class",
          label: "全部价类",
          optionKey: "price_classes",
        },
        {
          key: "relation",
          label: "全部价格关系",
          options: PRICE_RELATION_OPTIONS,
          defaultValue: "all",
        },
        { key: "status", label: "全部状态", options: STATUS_OPTIONS },
      ],
      columns: [
        {
          key: "row_no",
          label: "序号",
          sort: "row_no",
          className: "num",
          width: 62,
          format: (value) => String(value),
        },
        {
          key: "manufacturer",
          label: "工业企业",
          sort: "manufacturer",
          width: 120,
          format: formatText,
        },
        {
          key: "name",
          label: "卷烟名称",
          sort: "name",
          className: "name-cell",
          width: 240,
          format: formatText,
        },
        {
          key: "barcode",
          label: "卷烟条码",
          sort: "barcode",
          className: "mono",
          width: 140,
          format: formatText,
        },
        {
          key: "price_class",
          label: "价类细分",
          sort: "price_class",
          width: 92,
          type: "chip",
          format: formatText,
        },
        {
          key: "wholesale_price",
          label: "批发价",
          sort: "wholesale_price",
          className: "num",
          width: 92,
          format: formatPrice,
        },
        {
          key: "suggested_retail_price",
          label: "建议零售价",
          sort: "suggested_retail_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "market_retail_price",
          label: "当月零售价",
          sort: "market_retail_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "market_circulation_price",
          label: "当月流通价",
          sort: "market_circulation_price",
          className: "num",
          width: 104,
          format: formatPrice,
        },
        {
          key: "retail_wholesale_diff",
          label: "批零价差",
          sort: "retail_wholesale_diff",
          className: "num",
          width: 96,
          type: "price-delta",
          format: formatSignedPrice,
        },
        {
          key: "circulation_wholesale_diff",
          label: "流通价差",
          sort: "circulation_wholesale_diff",
          className: "num",
          width: 96,
          type: "price-delta",
          format: formatSignedPrice,
        },
        {
          key: "price_relation",
          label: "价格关系",
          sort: "price_relation",
          width: 88,
          type: "relation",
          format: formatText,
        },
        {
          key: "status",
          label: "状态",
          sort: "review_status",
          className: "col-status",
          width: 94,
          type: "status",
        },
      ],
      summaryCards: (summary) => [
        {
          label: "SKU 数量",
          value: summary.sku_count ?? summary.total_rows,
          tone: "",
          hint: "含待审核异常",
        },
        {
          label: "当月零售均价",
          value: formatPrice(summary.avg_market_retail_price),
          tone: "blue",
          hint: "元/条",
        },
        {
          label: "平均批零价差",
          value: formatSignedPrice(summary.avg_retail_wholesale_diff),
          tone:
            Number(summary.avg_retail_wholesale_diff) < 0
              ? "red"
              : "green",
          hint: "零售均价-批发均价",
        },
        {
          label: "倒挂 SKU",
          value: summary.inversion_count,
          tone: "red",
          hint: "流通价低于批发价",
        },
        {
          label: "溢价 SKU",
          value: summary.premium_count,
          tone: "green",
          hint: "流通价高于批发价",
        },
      ],
      detailFields: (item) => [
        { label: "工业企业", value: formatText(item.manufacturer) },
        { label: "卷烟条码", value: formatText(item.barcode), mono: true },
        { label: "卷烟名称", value: formatText(item.name), wide: true },
        { label: "价类细分", value: formatText(item.price_class) },
        { label: "高端烟", value: formatText(item.is_high_end) },
        { label: "高价位烟", value: formatText(item.is_high_price) },
        {
          label: "批发价（元/条）",
          value: formatPrice(item.wholesale_price),
        },
        {
          label: "建议零售价（元/条）",
          value: formatPrice(item.suggested_retail_price),
        },
        {
          label: "当月零售价（元/条）",
          value: formatPrice(item.market_retail_price),
        },
        {
          label: "当月流通价（元/条）",
          value: formatPrice(item.market_circulation_price),
        },
        {
          label: "批零价差（零售-批发）",
          value: formatSignedPrice(item.retail_wholesale_diff),
        },
        {
          label: "流通价差（流通-批发）",
          value: formatSignedPrice(item.circulation_wholesale_diff),
        },
        {
          label: "流通溢价率",
          value: formatDeltaPct(item.circulation_wholesale_pct),
        },
        {
          label: "零售对建议价偏差",
          value: formatSignedPrice(item.retail_suggested_diff),
        },
        { label: "价格关系", value: formatText(item.price_relation) },
        { label: "零售执行", value: formatText(item.retail_relation) },
      ],
    },
    points: {
      key: "points",
      label: "商品积分",
      apiBase: "/api/product-points",
      uploadEndpoint: "",
      queryEndpoint: () => "",
      exportEndpoint: (versionId) =>
        `/api/product-points/versions/${versionId}/export`,
      searchPlaceholder: "搜索商品名称、条码或生产厂商",
      uploadTitle: "商品积分由价格数据自动生成",
      uploadHint: "价格上传后自动联动生成，无需单独上传",
      uploadNote: "价格数据更新后自动生成大版本",
      emptyText: "请先在采集价格模块上传价格数据",
      minWidth: 1480,
      columns: [],
      filters: [],
      summaryCards: () => [],
      detailFields: () => [],
    },
  };

  const state = {
    module: "product",
    initialized: false,
    versions: [],
    activeVersionId: null,
    summary: null,
    total: 0,
    page: 1,
    pageSize: PAGE_SIZE,
    filters: {},
    sort: { field: "row_no", order: "asc" },
  };

  const settingsState = {
    active: false,
    loaded: false,
    saving: false,
    current: null,
    versions: [],
    today: "",
    defaultPlanDate: "",
    draft: [],
    error: "",
  };

  const pointsState = {
    versions: [],
    activeVersionId: null,
    detail: null,
    entries: [],
    filtered: [],
    page: 1,
    pageSize: PAGE_SIZE,
    filters: {
      search: "",
      manufacturer: "",
      price_class: "",
      price_subclass: "",
      inversion: false,
    },
    selection: new Set(),
    readOnly: false,
    mode: "draft",
    currentSmallVersion: null,
    dirty: false,
    saving: false,
    tab: "nurture",
    cycleId: null,
    weekCycles: [],
  };

  const incentiveState = {
    detail: null,
    periods: [],
    period: null,
    entries: [],
    filtered: [],
    page: 1,
    pageSize: PAGE_SIZE,
    filters: {
      search: "",
      manufacturer: "",
      price_class: "",
      price_subclass: "",
      positiveOnly: false,
    },
    selection: new Set(),
    readOnly: true,
    dirty: false,
    saving: false,
  };

  let viewSeq = 0;
  let confirmAction = null;
  let toastTimer = null;
  let uploading = false;
  let pendingUploadFile = null;
  let pendingPriceFile = null;
  let centerSeq = 0;

  const centerState = {
    overview: null,
    tree: null,
    monthId: null,
    weekId: null,
    weekCycles: [],
    loading: false,
  };

  const wizardState = {
    dataset: null,
    file: null,
    cycleId: null,
    check: null,
  };

  const CENTER_DATASETS = {
    product: {
      label: "商品信息",
      level: "month",
      module: "product",
      uploadable: true,
    },
    archive: {
      label: "客户档案",
      level: "month",
      module: "archive",
      uploadable: true,
    },
    price: {
      label: "采集价格",
      level: "month",
      module: "price",
      uploadable: true,
    },
    product_point: {
      label: "商品积分",
      level: "month",
      module: "points",
      uploadable: false,
      autoNote: "上传采集价格后自动生成",
    },
    inventory: {
      label: "商品库存",
      level: "week",
      module: "inventory",
      uploadable: true,
      deps: [{ label: "商品信息", gate: "hard" }],
    },
    customer: {
      label: "客户积分",
      level: "week",
      module: "customer",
      uploadable: true,
      deps: [
        { label: "客户档案", gate: "hard" },
        { label: "积分区间", gate: "soft" },
      ],
    },
    product_point_small: {
      label: "商品积分小版本",
      level: "week",
      module: "points",
      uploadable: false,
      autoNote: "在商品积分页面保存本期后生成",
    },
  };

  const CENTER_UPLOAD = {
    product: { url: "/api/upload", accept: ".xlsx" },
    archive: { url: "/api/archive/upload", accept: ".xlsx" },
    price: { url: "/api/price/upload", accept: ".xls,.xlsx" },
    inventory: { url: "/api/inventory/upload", accept: ".xlsx" },
    customer: { url: "/api/customer/upload", accept: ".xlsx" },
  };

  const CENTER_STATUS = {
    ready: { label: "已就绪", className: "is-ready" },
    anomaly: { label: "有异常", className: "is-anomaly" },
    missing: { label: "未上传", className: "is-missing" },
  };

  const $ = (id) => document.getElementById(id);
  const els = {
    uploadTrigger: $("uploadTrigger"),
    fileInput: $("fileInput"),
    versionCount: $("versionCount"),
    versionList: $("versionList"),
    versionTitle: $("versionTitle"),
    versionMeta: $("versionMeta"),
    exportBtn: $("exportBtn"),
    summaryCards: $("summaryCards"),
    reasonBar: $("reasonBar"),
    searchInput: $("searchInput"),
    filterGroup: $("filterGroup"),
    resetFilters: $("resetFilters"),
    tableHeadRow: $("tableHeadRow"),
    tableBody: $("tableBody"),
    dataTable: $("dataTable"),
    tablePanel: document.querySelector(".table-panel"),
    emptyState: $("emptyState"),
    emptyTitle: $("emptyTitle"),
    emptyText: $("emptyText"),
    pageInfo: $("pageInfo"),
    prevPage: $("prevPage"),
    nextPage: $("nextPage"),
    dataToolbar: $("dataToolbar"),
    versionSection: $("versionSection"),
    settingsButton: $("settingsButton"),
    settingsView: $("settingsView"),
    pointRangeBody: $("pointRangeBody"),
    pointRangeSave: $("pointRangeSave"),
    pointRangeReset: $("pointRangeReset"),
    pointRangeAdd: $("pointRangeAdd"),
    pointRangeNewValue: $("pointRangeNewValue"),
    pointRangeCurrent: $("pointRangeCurrent"),
    pointRangeStatus: $("pointRangeStatus"),
    pointRangeError: $("pointRangeError"),
    pointRangeHistory: $("pointRangeHistory"),
    pointRangeHistoryCount: $("pointRangeHistoryCount"),
    loadingOverlay: $("loadingOverlay"),
    drawerOverlay: $("drawerOverlay"),
    drawerTitle: $("drawerTitle"),
    drawerSubtitle: $("drawerSubtitle"),
    drawerBody: $("drawerBody"),
    drawerClose: $("drawerClose"),
    confirmOverlay: $("confirmOverlay"),
    confirmTitle: $("confirmTitle"),
    confirmText: $("confirmText"),
    confirmCancel: $("confirmCancel"),
    confirmDelete: $("confirmDelete"),
    dateOverlay: $("dateOverlay"),
    dateInput: $("dateInput"),
    dateCancel: $("dateCancel"),
    dateConfirm: $("dateConfirm"),
    monthOverlay: $("monthOverlay"),
    monthText: $("monthText"),
    monthSummary: $("monthSummary"),
    monthInput: $("monthInput"),
    monthWarnings: $("monthWarnings"),
    monthCancel: $("monthCancel"),
    monthConfirm: $("monthConfirm"),
    toast: $("toast"),
    moduleButtons: Array.from(document.querySelectorAll(".module-btn")),
    uploadTitle: document.querySelector("#uploadTrigger .upload-title"),
    uploadHint: document.querySelector("#uploadTrigger .upload-hint"),
    uploadNote: document.querySelector("#uploadTrigger .upload-note"),
    pointsView: $("pointsView"),
    pointsSummary: $("pointsSummary"),
    pointsSearch: $("pointsSearch"),
    pointsFilterGroup: $("pointsFilterGroup"),
    pointsInversionFilter: $("pointsInversionFilter"),
    pointsResetFilters: $("pointsResetFilters"),
    pointsCycleSelect: $("pointsCycleSelect"),
    pointsSave: $("pointsSave"),
    pointsBatchBar: $("pointsBatchBar"),
    pointsSelectionInfo: $("pointsSelectionInfo"),
    pointsBatchEnable: $("pointsBatchEnable"),
    pointsBatchDisable: $("pointsBatchDisable"),
    pointsBatchManual: $("pointsBatchManual"),
    pointsBatchClass: $("pointsBatchClass"),
    pointsBatchClear: $("pointsBatchClear"),
    pointsNotice: $("pointsNotice"),
    pointsTable: $("pointsTable"),
    pointsHeadRow: $("pointsHeadRow"),
    pointsBody: $("pointsBody"),
    pointsEmpty: $("pointsEmpty"),
    pointsEmptyTitle: $("pointsEmptyTitle"),
    pointsEmptyText: $("pointsEmptyText"),
    pointsPageInfo: $("pointsPageInfo"),
    pointsPrevPage: $("pointsPrevPage"),
    pointsNextPage: $("pointsNextPage"),
    pointsHistoryList: $("pointsHistoryList"),
    pointsHistoryCount: $("pointsHistoryCount"),
    pointsBackToDraft: $("pointsBackToDraft"),
    pointsTabs: $("pointsTabs"),
    pointsTabNurture: $("pointsTabNurture"),
    pointsTabIncentive: $("pointsTabIncentive"),
    nurturePointsPane: $("nurturePointsPane"),
    incentivePointsPane: $("incentivePointsPane"),
    incentiveSummary: $("incentiveSummary"),
    incentiveSearch: $("incentiveSearch"),
    incentiveFilterGroup: $("incentiveFilterGroup"),
    incentivePositiveFilter: $("incentivePositiveFilter"),
    incentiveResetFilters: $("incentiveResetFilters"),
    incentiveRetry: $("incentiveRetry"),
    incentiveSave: $("incentiveSave"),
    incentiveBatchBar: $("incentiveBatchBar"),
    incentiveSelectionInfo: $("incentiveSelectionInfo"),
    incentiveBatchEnable: $("incentiveBatchEnable"),
    incentiveBatchDisable: $("incentiveBatchDisable"),
    incentiveBatchManual: $("incentiveBatchManual"),
    incentiveBatchLock: $("incentiveBatchLock"),
    incentiveBatchClear: $("incentiveBatchClear"),
    incentiveNotice: $("incentiveNotice"),
    incentiveTable: $("incentiveTable"),
    incentiveHeadRow: $("incentiveHeadRow"),
    incentiveBody: $("incentiveBody"),
    incentiveEmpty: $("incentiveEmpty"),
    incentiveEmptyTitle: $("incentiveEmptyTitle"),
    incentiveEmptyText: $("incentiveEmptyText"),
    incentivePageInfo: $("incentivePageInfo"),
    incentivePrevPage: $("incentivePrevPage"),
    incentiveNextPage: $("incentiveNextPage"),
    incentiveHistoryList: $("incentiveHistoryList"),
    incentiveHistoryCount: $("incentiveHistoryCount"),
    incentiveBackToCurrent: $("incentiveBackToCurrent"),
    centerView: $("centerView"),
    centerNewMonth: $("centerNewMonth"),
    centerNewWeek: $("centerNewWeek"),
    centerMonthSelect: $("centerMonthSelect"),
    centerWeekSelect: $("centerWeekSelect"),
    centerCompletion: $("centerCompletion"),
    centerDeleteWeek: $("centerDeleteWeek"),
    centerNext: $("centerNext"),
    centerPipeline: $("centerPipeline"),
    centerTimeline: $("centerTimeline"),
    centerTree: $("centerTree"),
    cycleOverlay: $("cycleOverlay"),
    cycleTitle: $("cycleTitle"),
    cycleText: $("cycleText"),
    cycleLevel: $("cycleLevel"),
    cycleMonthField: $("cycleMonthField"),
    cycleMonth: $("cycleMonth"),
    cycleParentField: $("cycleParentField"),
    cycleParent: $("cycleParent"),
    cycleStartField: $("cycleStartField"),
    cycleEndField: $("cycleEndField"),
    cycleStart: $("cycleStart"),
    cycleEnd: $("cycleEnd"),
    cycleLabel: $("cycleLabel"),
    cycleError: $("cycleError"),
    cycleCancel: $("cycleCancel"),
    cycleConfirm: $("cycleConfirm"),
    wizardOverlay: $("wizardOverlay"),
    wizardTitle: $("wizardTitle"),
    wizardSubtitle: $("wizardSubtitle"),
    wizardMonth: $("wizardMonth"),
    wizardWeekField: $("wizardWeekField"),
    wizardWeek: $("wizardWeek"),
    wizardDeps: $("wizardDeps"),
    wizardExtra: $("wizardExtra"),
    wizardFile: $("wizardFile"),
    wizardFileName: $("wizardFileName"),
    wizardFileHint: $("wizardFileHint"),
    wizardError: $("wizardError"),
    wizardCancel: $("wizardCancel"),
    wizardConfirm: $("wizardConfirm"),
  };

  const TRASH_ICON = `
    <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
      <path d="M4 7h16M9 7V5h6v2M7 7l1 12h8l1-12M10 11v5M14 11v5"
            fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;

  function config() {
    return MODULE_CONFIGS[state.module];
  }

  async function api(path, options = {}) {
    const response = await fetch(path, options);
    if (!response.ok) {
      let message = `请求失败（${response.status}）`;
      let detail = null;
      try {
        const data = await response.json();
        detail = data.detail;
        if (typeof data.detail === "string") {
          message = data.detail;
        } else if (data.detail && typeof data.detail === "object") {
          message = data.detail.message || JSON.stringify(data.detail);
        }
      } catch {
        /* 保留默认错误信息 */
      }
      const error = new Error(message);
      error.detail = detail;
      throw error;
    }
    if (response.status === 204) {
      return null;
    }
    return response.json();
  }

  function formatVersion(key) {
    if (!/^\d{14}$/.test(key || "")) {
      return key || "";
    }
    return (
      `${key.slice(0, 4)}-${key.slice(4, 6)}-${key.slice(6, 8)} ` +
      `${key.slice(8, 10)}:${key.slice(10, 12)}:${key.slice(12, 14)}`
    );
  }

  function statusInfo(item) {
    if (item.review_status === "待审核") {
      return { label: "待审核", className: "badge-danger" };
    }
    return { label: "正常", className: "badge-success" };
  }

  function makeBadge(item) {
    const info = statusInfo(item);
    const badge = document.createElement("span");
    badge.className = `badge ${info.className}`;
    badge.textContent = info.label;
    return badge;
  }

  function toast(message, type = "success", duration = 3800) {
    if (toastTimer) {
      clearTimeout(toastTimer);
    }
    els.toast.textContent = message;
    els.toast.className = `toast${type === "error" ? " is-error" : ""}`;
    toastTimer = setTimeout(() => {
      els.toast.classList.add("hidden");
    }, duration);
  }

  function setLoading(show) {
    els.loadingOverlay.classList.toggle("hidden", !show);
  }

  function setControlsEnabled(enabled) {
    els.exportBtn.disabled = !enabled;
    els.searchInput.disabled = !enabled;
    els.resetFilters.disabled = !enabled;
    els.filterGroup
      .querySelectorAll("select")
      .forEach((select) => (select.disabled = !enabled));
  }

  function setTableEmpty(show, title = "", text = "") {
    els.emptyState.classList.toggle("hidden", !show);
    els.tablePanel.classList.toggle("is-empty", show);
    if (show) {
      els.emptyTitle.textContent = title;
      els.emptyText.textContent = text;
    }
  }

  function refreshSortMarks() {
    els.tableHeadRow
      .querySelectorAll("th[data-sort]")
      .forEach((th) => {
        const oldMark = th.querySelector(".sort-mark");
        if (oldMark) {
          oldMark.remove();
        }
        th.removeAttribute("aria-sort");
        if (th.dataset.sort === state.sort.field) {
          th.setAttribute(
            "aria-sort",
            state.sort.order === "asc" ? "ascending" : "descending"
          );
          const mark = document.createElement("span");
          mark.className = "sort-mark";
          mark.textContent = state.sort.order === "asc" ? "▲" : "▼";
          th.append(mark);
        }
      });
  }

  function defaultFilters() {
    const filters = { search: "" };
    for (const filter of config().filters) {
      filters[filter.key] =
        filter.defaultValue ??
        (filter.key === "status" ? "all" : "");
    }
    return filters;
  }

  // ---------- module / header ----------

  function setUploading(show) {
    uploading = show;
    els.uploadTrigger.classList.toggle("is-uploading", show);
    els.moduleButtons.forEach((button) => (button.disabled = show));
    els.settingsButton.disabled = show;
    if (show) {
      els.uploadTitle.textContent = "正在解析文件…";
      els.uploadHint.textContent = "请稍候，正在清洗并写入本地数据库";
    } else if (state.module === "center") {
      els.uploadTitle.textContent = "上传数据";
      els.uploadHint.textContent = "在下方流水线卡片中选择要上传的数据";
    } else {
      els.uploadTitle.textContent = config().uploadTitle;
      els.uploadHint.textContent = config().uploadHint;
    }
  }

  function updateModuleUI() {
    for (const button of els.moduleButtons) {
      const active = button.dataset.module === state.module;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    }
    if (state.module === "center") {
      els.centerView.classList.remove("hidden");
      els.pointsView.classList.add("hidden");
      els.settingsView.classList.add("hidden");
      els.summaryCards.classList.add("hidden");
      els.reasonBar.classList.add("hidden");
      els.dataToolbar.classList.add("hidden");
      els.tablePanel.classList.add("hidden");
      els.uploadTrigger.classList.add("hidden");
      els.versionSection.classList.add("hidden");
      els.exportBtn.classList.add("hidden");
      els.settingsButton.classList.remove("active");
      document.title = "版本中心 · 数据管理";
      setUploading(false);
      return;
    }
    els.centerView.classList.add("hidden");
    const isPoints = state.module === "points";
    els.searchInput.placeholder = config().searchPlaceholder;
    els.fileInput.accept = (
      config().fileExtensions || [".xlsx"]
    ).join(",");
    els.uploadNote.textContent =
      config().uploadNote || "按文件名时间戳自动生成版本";
    els.pointsView.classList.toggle("hidden", !isPoints);
    els.summaryCards.classList.toggle("hidden", isPoints);
    els.dataToolbar.classList.toggle("hidden", isPoints);
    els.tablePanel.classList.toggle("hidden", isPoints);
    els.uploadTrigger.classList.toggle("hidden", isPoints);
    els.versionSection.classList.remove("hidden");
    els.exportBtn.classList.toggle("hidden", false);
    if (isPoints) {
      els.reasonBar.classList.add("hidden");
    }
    document.title = `${config().label} · 数据管理`;
    setUploading(false);
  }

  function renderTableHead() {
    els.tableHeadRow.replaceChildren();
    els.dataTable.style.minWidth = `${config().minWidth}px`;

    for (const column of config().columns) {
      const th = document.createElement("th");
      th.textContent = column.label;
      if (column.className) {
        th.className = column.className;
      }
      if (column.width) {
        th.style.width = `${column.width}px`;
      }
      if (column.sort) {
        th.dataset.sort = column.sort;
        th.tabIndex = 0;
        th.setAttribute("role", "button");
        th.addEventListener("click", () => changeSort(column.sort));
        th.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            changeSort(column.sort);
          }
        });
      }
      els.tableHeadRow.append(th);
    }
    refreshSortMarks();
  }

  function changeSort(field) {
    if (state.sort.field === field) {
      state.sort.order = state.sort.order === "asc" ? "desc" : "asc";
    } else {
      state.sort.field = field;
      state.sort.order = "asc";
    }
    state.page = 1;
    refreshRecordsOnly();
  }

  async function activateModule(moduleKey) {
    closeCycleModal();
    closeUploadWizard();
    if (settingsState.active) {
      exitSettings();
    }
    if (moduleKey === "center") {
      await activateCenter();
      return;
    }
    if (moduleKey === "points") {
      await activatePointsModule();
      return;
    }
    if (state.module === moduleKey && state.initialized) {
      return;
    }
    state.module = moduleKey;
    state.initialized = true;
    state.versions = [];
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    state.sort = { field: "row_no", order: "asc" };
    state.filters = defaultFilters();
    viewSeq += 1;

    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();
    updateModuleUI();
    renderTableHead();
    renderVersions();
    renderFilterOptions(null);
    clearView();
    await loadVersions();
  }

  // ---------- version center ----------

  function formatCenterVersion(key) {
    if (!key) {
      return "—";
    }
    if (/^\d{14}$/.test(key)) {
      return formatVersion(key);
    }
    if (/^\d{4}-\d{2}$/.test(key)) {
      return `${key.slice(0, 4)}年${key.slice(5, 7)}月`;
    }
    return String(key);
  }

  function addDays(value, days) {
    const date = new Date(`${value}T00:00:00`);
    date.setDate(date.getDate() + days);
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  async function activateCenter() {
    if (settingsState.active) {
      exitSettings();
    }
    state.module = "center";
    state.initialized = true;
    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();
    updateModuleUI();
    els.versionTitle.textContent = "版本中心";
    els.versionMeta.textContent =
      "按周期组织所有数据版本 · 先完成月度基线，再更新本周数据";
    await loadCenter();
  }

  async function loadCenter(monthId = centerState.monthId, weekId = centerState.weekId) {
    centerSeq += 1;
    const seq = centerSeq;
    centerState.loading = true;
    try {
      const params = new URLSearchParams();
      if (monthId) {
        params.set("month_cycle_id", monthId);
      }
      if (weekId) {
        params.set("week_cycle_id", weekId);
      }
      const [overview, weekCycles] = await Promise.all([
        api(`/api/version-center/overview?${params.toString()}`),
        api("/api/version-center/cycles?level=week"),
      ]);
      if (seq !== centerSeq || state.module !== "center") {
        return;
      }
      centerState.overview = overview;
      centerState.weekCycles = weekCycles;
      centerState.monthId = overview.month_cycle?.id ?? null;
      centerState.weekId = overview.week_cycle?.id ?? null;
      renderCenter();
      if (centerState.monthId) {
        await loadCenterTree(centerState.monthId);
      } else {
        els.centerTree.replaceChildren();
      }
    } catch (error) {
      if (seq === centerSeq) {
        toast(`无法读取版本中心：${error.message}`, "error", 6000);
      }
    } finally {
      if (seq === centerSeq) {
        centerState.loading = false;
      }
    }
  }

  function renderCenter() {
    const overview = centerState.overview;
    if (!overview) {
      return;
    }
    if (!overview.months.length) {
      els.centerMonthSelect.replaceChildren(
        new Option("暂无月度大版本", "")
      );
      els.centerWeekSelect.replaceChildren(
        new Option("暂无周度小版本", "")
      );
      els.centerCompletion.replaceChildren();
      renderCenterNext([]);
      renderCenterPipeline();
      renderCenterTimeline();
      els.centerTree.replaceChildren(
        emptyCenterHint("还没有月度大版本，点击右上角「新建大版本」开始。")
      );
      return;
    }

    fillCenterSelect(
      els.centerMonthSelect,
      overview.months,
      overview.month_cycle?.id,
      "请选择月度大版本"
    );
    const weeks = overview.weeks || [];
    fillCenterSelect(
      els.centerWeekSelect,
      weeks,
      overview.week_cycle?.id,
      "请选择周度小版本"
    );
    els.centerWeekSelect.disabled = !weeks.length;
    els.centerDeleteWeek.disabled = !overview.week_cycle;
    renderCenterCompletion(overview);
    renderCenterNext(overview.next_actions || []);
    renderCenterPipeline();
    renderCenterTimeline();
  }

  function fillCenterSelect(select, items, selectedId, placeholder) {
    select.replaceChildren();
    const empty = new Option(placeholder, "");
    empty.disabled = true;
    select.append(empty);
    for (const item of items) {
      const option = new Option(
        `${item.label}（${item.period_start} ~ ${item.period_end}）`,
        String(item.id)
      );
      select.append(option);
    }
    select.value = selectedId ? String(selectedId) : "";
    if (!select.value && items.length) {
      select.value = String(items[0].id);
    }
  }

  function renderCenterCompletion(overview) {
    els.centerCompletion.replaceChildren(
      completionPill("月度基线", overview.month_completion),
      completionPill("本周数据", overview.week_completion)
    );
  }

  function completionPill(label, completion) {
    const pill = document.createElement("span");
    pill.className = "completion-pill";
    const ring = document.createElement("span");
    ring.className = "completion-ring";
    ring.textContent = `${completion.percent}%`;
    ring.style.background =
      completion.percent >= 100
        ? "#12b76a"
        : completion.percent >= 50
          ? "#f79009"
          : "#2563eb";
    const text = document.createElement("span");
    text.innerHTML = `${label} <strong>${completion.ready + completion.anomaly}/${completion.total}</strong>`;
    if (completion.anomaly) {
      text.innerHTML += ` · 异常 ${completion.anomaly}`;
    }
    pill.append(ring, text);
    return pill;
  }

  function renderCenterNext(actions) {
    const head = document.createElement("div");
    head.className = "center-next-head";
    const title = document.createElement("h3");
    title.textContent = "现在该做什么";
    const note = document.createElement("span");
    note.textContent = actions.length
      ? "按顺序完成，数据会自动串联到对应版本"
      : "当前周期数据已准备齐全";
    head.append(title, note);

    const list = document.createElement("div");
    list.className = "center-next-list";
    if (!actions.length) {
      const empty = document.createElement("div");
      empty.className = "center-next-empty";
      empty.textContent = "本周期所有关键数据都已就绪，可以继续审核或导出。";
      list.append(empty);
    } else {
      actions.forEach((action, index) => {
        const item = document.createElement("div");
        item.className = "center-next-item";
        const number = document.createElement("span");
        number.className = "center-next-index";
        number.textContent = String(index + 1);
        const copy = document.createElement("span");
        copy.className = "center-next-copy";
        const label = document.createElement("strong");
        label.textContent = action.label;
        const detail = document.createElement("small");
        detail.textContent = action.detail || "";
        copy.append(label, detail);
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-ghost btn-small";
        button.textContent = "去处理";
        button.addEventListener("click", () => handleCenterAction(action));
        item.append(number, copy, button);
        list.append(item);
      });
    }
    els.centerNext.replaceChildren(head, list);
  }

  function handleCenterAction(action) {
    if (action.action === "create_month") {
      openCycleModal("month");
      return;
    }
    if (action.action === "create_week") {
      openCycleModal("week");
      return;
    }
    if (action.action === "upload") {
      openUploadWizard(action.dataset);
      return;
    }
    if (action.action === "review") {
      const card = findCenterCard(action.dataset);
      if (card?.effective) {
        openDatasetVersion(action.dataset, card.effective.id);
      }
      return;
    }
    if (action.action === "edit_points") {
      activateModule("points");
    }
  }

  function findCenterCard(dataset) {
    const overview = centerState.overview;
    if (!overview) {
      return null;
    }
    return [...overview.month_cards, ...overview.week_cards].find(
      (card) => card.dataset === dataset
    );
  }

  function renderCenterPipeline() {
    const overview = centerState.overview;
    const columns = [
      buildBaseColumn(overview),
      buildDatasetColumn("月度数据", "构建本月数据基线", overview?.month_cards || [], "month"),
      buildDatasetColumn("周度数据", "基于月度基线更新", overview?.week_cards || [], "week"),
    ];
    els.centerPipeline.replaceChildren(...columns);
  }

  function buildBaseColumn(overview) {
    const column = document.createElement("section");
    column.className = "pipeline-column";
    const head = pipelineHead("基础规则", "长期有效，月度大版本引用其快照", "基础");
    const card = document.createElement("div");
    card.className = "dataset-card";
    const pointRange = overview?.point_range;
    card.classList.add(pointRange ? "is-ready" : "is-missing");

    const cardHead = document.createElement("div");
    cardHead.className = "dataset-card-head";
    const titleWrap = document.createElement("span");
    titleWrap.className = "dataset-card-title";
    titleWrap.innerHTML = `<span class="dataset-dot"></span><strong>积分区间</strong>`;
    const badge = document.createElement("span");
    badge.className = "dataset-status";
    badge.textContent = pointRange ? "已就绪" : "未设置";
    cardHead.append(titleWrap, badge);

    const meta = document.createElement("div");
    meta.className = "dataset-meta";
    if (pointRange) {
      meta.innerHTML =
        `<span>方案日期 <strong>${pointRange.version_key}</strong></span>` +
        `<span>区间数 ${pointRange.total_rows} · 更新 ${pointRange.uploaded_at || "—"}</span>`;
    } else {
      meta.textContent = "尚未配置积分区间，客户积分将无法按区间分档。";
    }

    const actions = document.createElement("div");
    actions.className = "dataset-actions";
    const settingsButton = document.createElement("button");
    settingsButton.type = "button";
    settingsButton.className = "btn btn-ghost btn-small";
    settingsButton.textContent = "去设置";
    settingsButton.addEventListener("click", () => enterSettings());
    actions.append(settingsButton);

    if (pointRange && overview?.month_cycle) {
      const bindButton = document.createElement("button");
      bindButton.type = "button";
      bindButton.className = "btn btn-ghost btn-small";
      bindButton.textContent = "更新引用";
      bindButton.addEventListener("click", () =>
        bindPointRange(overview.month_cycle.id, pointRange.id)
      );
      actions.append(bindButton);
    }

    card.append(cardHead, meta, actions);
    column.append(head, card);
    return column;
  }

  function buildDatasetColumn(title, subtitle, cards, level) {
    const column = document.createElement("section");
    column.className = "pipeline-column";
    column.append(
      pipelineHead(
        title,
        subtitle,
        level === "month" ? "基线" : "执行"
      )
    );

    const hasCycle =
      level === "month"
        ? Boolean(centerState.overview?.month_cycle)
        : Boolean(centerState.overview?.week_cycle);

    if (!hasCycle) {
      column.append(
        emptyCenterHint(
          level === "month"
            ? "请先新建月度大版本，再上传月度数据。"
            : "请先新建周度小版本，再上传本周数据。"
        )
      );
      return column;
    }

    for (const card of cards) {
      column.append(renderDatasetCard(card, level));
    }
    return column;
  }

  function pipelineHead(title, subtitle, flow) {
    const head = document.createElement("div");
    head.className = "pipeline-column-head";
    const copy = document.createElement("div");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const text = document.createElement("p");
    text.textContent = subtitle;
    copy.append(heading, text);
    const chip = document.createElement("span");
    chip.className = "pipeline-flow";
    chip.textContent = flow;
    head.append(copy, chip);
    return head;
  }

  function renderDatasetCard(card, level) {
    const meta = CENTER_DATASETS[card.dataset] || {};
    const status = CENTER_STATUS[card.status] || CENTER_STATUS.missing;
    const element = document.createElement("article");
    element.className = `dataset-card ${status.className}`;
    if (meta.autoNote) {
      element.classList.add("is-auto");
    }

    const head = document.createElement("div");
    head.className = "dataset-card-head";
    const titleWrap = document.createElement("span");
    titleWrap.className = "dataset-card-title";
    titleWrap.innerHTML = `<span class="dataset-dot"></span><strong>${card.label}</strong>`;
    const badge = document.createElement("span");
    badge.className = "dataset-status";
    badge.textContent = status.label;
    head.append(titleWrap, badge);

    const metaBox = document.createElement("div");
    metaBox.className = "dataset-meta";
    if (card.effective) {
      metaBox.innerHTML =
        `<span>当前版本 <strong>${formatCenterVersion(card.effective.version_key)}</strong></span>` +
        `<span>上传 ${card.effective.uploaded_at || "—"}` +
        ` · 记录 ${card.effective.total_rows}` +
        (card.pending_rows ? ` · 待审 ${card.pending_rows}` : "") +
        `</span>` +
        (card.versions_count > 1
          ? `<span>本周期共 ${card.versions_count} 个版本</span>`
          : "");
    } else {
      metaBox.textContent = "尚未上传";
    }

    const deps = document.createElement("div");
    deps.className = "dataset-deps";
    for (const dep of meta.deps || []) {
      const chip = document.createElement("span");
      chip.className = `dep-chip${dep.gate === "hard" ? " is-hard" : ""}`;
      chip.textContent = `${dep.label} ${dep.gate === "hard" ? "强依赖" : "弱依赖"}`;
      deps.append(chip);
    }

    const actions = document.createElement("div");
    actions.className = "dataset-actions";

    if (card.effective) {
      const viewButton = document.createElement("button");
      viewButton.type = "button";
      viewButton.className = "btn btn-ghost btn-small";
      viewButton.textContent = "查看";
      viewButton.addEventListener("click", () =>
        openDatasetVersion(card.dataset, card.effective.id)
      );
      actions.append(viewButton);
    }

    if (meta.uploadable) {
      const uploadButton = document.createElement("button");
      uploadButton.type = "button";
      uploadButton.className = "btn btn-ghost btn-small";
      uploadButton.textContent = card.effective ? "上传更新" : "上传";
      uploadButton.addEventListener("click", () =>
        openUploadWizard(card.dataset)
      );
      actions.append(uploadButton);
    } else if (card.dataset === "product_point") {
      const openButton = document.createElement("button");
      openButton.type = "button";
      openButton.className = "btn btn-ghost btn-small";
      openButton.textContent = "打开商品积分";
      openButton.addEventListener("click", () => activateModule("points"));
      actions.append(openButton);
    } else if (card.dataset === "product_point_small") {
      const editButton = document.createElement("button");
      editButton.type = "button";
      editButton.className = "btn btn-ghost btn-small";
      editButton.textContent = "维护本期";
      editButton.addEventListener("click", () => activateModule("points"));
      actions.append(editButton);
    }

    if (card.versions_count > 0) {
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除当前生效版本";
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", () => {
        if (card.effective) {
          askDeleteCenterVersion(
            card.dataset,
            card.effective.id,
            `${card.label} ${formatCenterVersion(card.effective.version_key)}`
          );
        }
      });
      actions.append(deleteButton);
    }

    element.append(head, metaBox);
    if (deps.children.length) {
      element.append(deps);
    }
    if (meta.autoNote) {
      const note = document.createElement("span");
      note.className = "dataset-auto-note";
      note.textContent = meta.autoNote;
      element.append(note);
    }
    element.append(actions);
    return element;
  }

  function renderCenterTimeline() {
    const overview = centerState.overview;
    els.centerTimeline.replaceChildren();
    if (!overview?.months.length) {
      els.centerTimeline.append(
        emptyCenterHint("创建月度大版本后，这里会显示月份与周度版本时间轴。")
      );
      return;
    }
    for (const month of overview.months) {
      const block = document.createElement("div");
      block.className = "timeline-month";
      if (month.id === overview.month_cycle?.id) {
        block.classList.add("is-active");
      }
      const head = document.createElement("div");
      head.className = "timeline-month-head";
      const label = document.createElement("strong");
      label.textContent = month.label;
      const range = document.createElement("span");
      range.textContent = `${month.period_start} ~ ${month.period_end}`;
      head.append(label, range);
      head.addEventListener("click", () => loadCenter(month.id, null));

      const weeks = document.createElement("div");
      weeks.className = "timeline-weeks";
      const monthWeeks = centerState.weekCycles.filter(
        (week) => week.parent_id === month.id
      );
      if (!monthWeeks.length) {
        const empty = document.createElement("span");
        empty.className = "timeline-week is-empty";
        empty.textContent = "尚无周度版本";
        weeks.append(empty);
      } else {
        for (const week of monthWeeks) {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "timeline-week";
          chip.textContent = week.label;
          if (week.id === overview.week_cycle?.id) {
            chip.classList.add("is-active");
          }
          chip.addEventListener("click", (event) => {
            event.stopPropagation();
            loadCenter(month.id, week.id);
          });
          weeks.append(chip);
        }
      }
      block.append(head, weeks);
      els.centerTimeline.append(block);
    }
  }

  async function loadCenterTree(monthId) {
    try {
      const tree = await api(`/api/version-center/tree/${monthId}`);
      if (state.module !== "center" || centerState.monthId !== monthId) {
        return;
      }
      centerState.tree = tree;
      renderCenterTree();
    } catch (error) {
      toast(`无法读取版本树：${error.message}`, "error", 6000);
    }
  }

  function renderCenterTree() {
    const tree = centerState.tree;
    els.centerTree.replaceChildren();
    if (!tree) {
      return;
    }
    const month = document.createElement("div");
    month.className = "tree-month";
    const head = document.createElement("div");
    head.className = "tree-month-head";
    const title = document.createElement("span");
    title.textContent = `${tree.month_cycle.label} · ${tree.month_cycle.period_start} ~ ${tree.month_cycle.period_end}`;
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "btn btn-ghost btn-small";
    deleteButton.textContent = "删除大版本";
    deleteButton.addEventListener("click", () =>
      askDeleteCenterCycle(tree.month_cycle)
    );
    head.append(title, deleteButton);

    const body = document.createElement("div");
    body.className = "tree-body";
    for (const group of tree.month_datasets) {
      body.append(renderTreeGroup(group));
    }
    const weeks = document.createElement("div");
    weeks.className = "tree-weeks";
    if (!tree.weeks.length) {
      weeks.append(emptyCenterHint("该月还没有周度小版本。"));
    } else {
      for (const week of tree.weeks) {
        weeks.append(renderTreeWeek(week));
      }
    }
    body.append(weeks);
    month.append(head, body);
    els.centerTree.append(month);
  }

  function renderTreeGroup(group) {
    const element = document.createElement("div");
    element.className = "tree-group";
    const title = document.createElement("div");
    title.className = "tree-group-title";
    title.innerHTML = `<span>${group.label}</span><span>${group.versions.length} 个版本</span>`;
    element.append(title);
    if (!group.versions.length) {
      element.append(emptyCenterHint("暂无版本"));
      return element;
    }
    for (const version of group.versions) {
      element.append(renderTreeVersion(group.dataset, version));
    }
    return element;
  }

  function renderTreeVersion(dataset, version) {
    const row = document.createElement("div");
    row.className = "tree-version";
    if (version.is_effective) {
      row.classList.add("is-effective");
    }
    const copy = document.createElement("div");
    copy.className = "tree-version-copy";
    const title = document.createElement("strong");
    title.textContent =
      formatCenterVersion(version.version_key) +
      (version.is_effective ? " · 当前生效" : "");
    const sub = document.createElement("small");
    sub.textContent =
      `${version.uploaded_at || "—"} · 记录 ${version.total_rows}` +
      (version.pending_rows ? ` · 待审 ${version.pending_rows}` : "");
    copy.append(title, sub);

    const actions = document.createElement("span");
    const viewButton = document.createElement("button");
    viewButton.type = "button";
    viewButton.className = "icon-btn";
    viewButton.title = "查看该版本";
    viewButton.innerHTML = `
      <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
        <path d="M4 12s3-6 8-6 8 6 8 6-3 6-8 6-8-6-8-6Z" fill="none" stroke="currentColor" stroke-width="1.6"/>
        <circle cx="12" cy="12" r="2.4" fill="none" stroke="currentColor" stroke-width="1.6"/>
      </svg>`;
    viewButton.addEventListener("click", () =>
      openDatasetVersion(dataset, version.id)
    );
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "icon-btn";
    deleteButton.title = "删除该版本";
    deleteButton.innerHTML = TRASH_ICON;
    deleteButton.addEventListener("click", () =>
      askDeleteCenterVersion(
        dataset,
        version.id,
        `${CENTER_DATASETS[dataset]?.label || dataset} ${formatCenterVersion(version.version_key)}`
      )
    );
    actions.append(viewButton, deleteButton);
    row.append(copy, actions);
    return row;
  }

  function renderTreeWeek(week) {
    const element = document.createElement("div");
    element.className = "tree-week";
    const head = document.createElement("div");
    head.className = "tree-week-head";
    const title = document.createElement("span");
    title.textContent = `${week.label} · ${week.period_start} ~ ${week.period_end}`;
    const actions = document.createElement("span");
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "btn btn-ghost btn-small";
    deleteButton.textContent = "删除小版本";
    deleteButton.addEventListener("click", () => askDeleteCenterCycle(week));
    actions.append(deleteButton);
    head.append(title, actions);

    const body = document.createElement("div");
    body.className = "tree-body";
    for (const group of week.datasets) {
      body.append(renderTreeGroup(group));
    }
    element.append(head, body);
    return element;
  }

  function emptyCenterHint(text) {
    const empty = document.createElement("div");
    empty.className = "tree-empty";
    empty.textContent = text;
    return empty;
  }

  async function openDatasetVersion(dataset, versionId) {
    const meta = CENTER_DATASETS[dataset];
    if (!meta) {
      return;
    }
    if (dataset === "product_point_small") {
      try {
        const data = await api(
          `/api/product-points/small-versions/${versionId}`
        );
        await activateModule("points");
        await selectPointsVersion(data.version.id);
        await viewPointsSmallVersion(versionId);
      } catch (error) {
        toast(error.message, "error", 6000);
      }
      return;
    }
    if (dataset === "product_point") {
      await activateModule("points");
      await selectPointsVersion(versionId);
      return;
    }
    await activateModule(meta.module);
    await selectVersion(versionId);
  }

  async function bindPointRange(cycleId, pointRangeId) {
    try {
      await api(`/api/version-center/cycles/${cycleId}/point-range`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ point_range_version_id: pointRangeId }),
      });
      toast("已更新本月积分区间引用", "success");
      await loadCenter(centerState.monthId, centerState.weekId);
    } catch (error) {
      toast(error.message, "error", 6000);
    }
  }

  // ---------- center delete ----------

  function askDeleteCenterVersion(dataset, versionId, label) {
    openConfirm({
      title: "删除数据版本",
      text: `将删除「${label}」这个版本，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteCenterVersion(dataset, versionId),
    });
  }

  async function deleteCenterVersion(dataset, versionId, force = false) {
    setLoading(true);
    try {
      const suffix = force ? "?force=true" : "";
      await api(
        `/api/version-center/versions/${dataset}/${versionId}${suffix}`,
        { method: "DELETE" }
      );
      toast("数据版本已删除", "success");
      await loadCenter(centerState.monthId, centerState.weekId);
    } catch (error) {
      if (error.detail?.code === "referenced" && !force) {
        const labels = (error.detail.references || [])
          .map((item) => item.label)
          .join("、");
        openConfirm({
          title: "该版本仍被下游引用",
          text:
            `${error.message}` +
            (labels ? `：${labels}。` : "。") +
            "下游数据会保留，并标记为“来源已失效”。",
          confirmLabel: "仍要删除",
          danger: true,
          action: () => deleteCenterVersion(dataset, versionId, true),
        });
      } else {
        toast(error.message, "error", 6000);
      }
    } finally {
      setLoading(false);
    }
  }

  function askDeleteCenterCycle(cycle) {
    const isMonth = cycle.level === "month";
    openConfirm({
      title: `删除${isMonth ? "月度大版本" : "周度小版本"}「${cycle.label}」`,
      text:
        "只有周期内没有任何数据版本" +
        (isMonth ? "和下级周度小版本" : "") +
        "时才允许删除。请先清理周期内的版本。",
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteCenterCycle(cycle),
    });
  }

  async function deleteCenterCycle(cycle) {
    setLoading(true);
    try {
      await api(`/api/version-center/cycles/${cycle.id}`, {
        method: "DELETE",
      });
      toast("周期已删除", "success");
      await loadCenter(
        cycle.level === "month" ? null : cycle.parent_id,
        null
      );
    } catch (error) {
      if (error.detail?.code === "cycle_not_empty") {
        const details = error.detail.details || [];
        const text = details
          .slice(0, 4)
          .map((item) =>
            item.type === "cycle"
              ? `下级周期「${item.label}」`
              : `${item.label}版本`
          )
          .join("、");
        toast(
          `无法删除：周期内仍有 ${text}${details.length > 4 ? " 等" : ""}`,
          "error",
          7000
        );
      } else {
        toast(error.message, "error", 6000);
      }
    } finally {
      setLoading(false);
    }
  }

  // ---------- cycle modal ----------

  function openCycleModal(level) {
    const months = centerState.overview?.months || [];
    els.cycleLevel.value = level;
    els.cycleError.textContent = "";
    els.cycleError.classList.add("hidden");
    els.cycleLabel.value = "";
    const today = todayValue();
    if (level === "month") {
      els.cycleTitle.textContent = "新建月度大版本";
      els.cycleText.textContent =
        "月度大版本是本月所有数据的基础容器，同一自然月只建立一次。";
      els.cycleMonthField.classList.remove("hidden");
      els.cycleParentField.classList.add("hidden");
      els.cycleStartField.classList.add("hidden");
      els.cycleEndField.classList.add("hidden");
      els.cycleMonth.value = today.slice(0, 7);
    } else {
      els.cycleTitle.textContent = "新建周度小版本";
      els.cycleText.textContent =
        "周度小版本必须归属某个月度大版本，可自定义起止日期。";
      els.cycleMonthField.classList.add("hidden");
      els.cycleParentField.classList.remove("hidden");
      els.cycleStartField.classList.remove("hidden");
      els.cycleEndField.classList.remove("hidden");
      els.cycleParent.replaceChildren();
      for (const month of months) {
        els.cycleParent.append(
          new Option(month.label, String(month.id))
        );
      }
      if (centerState.monthId) {
        els.cycleParent.value = String(centerState.monthId);
      }
      const monthCycle = months.find(
        (month) => month.id === centerState.monthId
      );
      const start =
        monthCycle && monthCycle.period_start > today
          ? monthCycle.period_start
          : today;
      els.cycleStart.value = start;
      els.cycleEnd.value = addDays(start, 6);
    }
    els.cycleOverlay.classList.remove("hidden");
    els.cycleConfirm.focus();
  }

  function closeCycleModal() {
    els.cycleOverlay.classList.add("hidden");
  }

  async function confirmCycle() {
    const level = els.cycleLevel.value;
    const payload = { level };
    if (level === "month") {
      if (!els.cycleMonth.value) {
        showCycleError("请选择所属月份");
        return;
      }
      payload.period_start = `${els.cycleMonth.value}-01`;
      payload.label = els.cycleLabel.value.trim() || undefined;
    } else {
      if (!els.cycleParent.value) {
        showCycleError("请选择所属月度大版本");
        return;
      }
      if (!els.cycleStart.value || !els.cycleEnd.value) {
        showCycleError("请填写周期起止日期");
        return;
      }
      payload.parent_id = Number(els.cycleParent.value);
      payload.period_start = els.cycleStart.value;
      payload.period_end = els.cycleEnd.value;
      payload.label = els.cycleLabel.value.trim() || undefined;
    }
    try {
      const cycle = await api("/api/version-center/cycles", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      closeCycleModal();
      toast("周期已创建", "success");
      await loadCenter(
        level === "month" ? cycle.id : cycle.parent_id,
        level === "week" ? cycle.id : null
      );
    } catch (error) {
      showCycleError(error.message);
    }
  }

  function showCycleError(message) {
    els.cycleError.textContent = message;
    els.cycleError.classList.remove("hidden");
  }

  // ---------- upload wizard ----------

  function openUploadWizard(dataset, presetFile = null) {
    const meta = CENTER_DATASETS[dataset];
    const config = CENTER_UPLOAD[dataset];
    if (!meta || !config) {
      toast("该数据由系统自动生成，无需单独上传", "error", 5000);
      return;
    }
    const overview = centerState.overview;
    if (!overview?.months.length) {
      toast("请先新建月度大版本", "error", 5000);
      openCycleModal("month");
      return;
    }

    wizardState.dataset = dataset;
    wizardState.file = presetFile || null;
    wizardState.check = null;
    wizardState.cycleId = null;
    els.wizardTitle.textContent = `上传${meta.label}`;
    els.wizardSubtitle.textContent =
      meta.level === "month"
        ? "选择所属月度大版本，系统会先检查上游依赖。"
        : "选择所属月度大版本和本周小版本，系统会先检查上游依赖。";
    els.wizardError.textContent = "";
    els.wizardError.classList.add("hidden");
    els.wizardFile.accept = config.accept;
    els.wizardFile.value = "";
    els.wizardFileName.textContent = presetFile
      ? presetFile.name
      : "点击选择文件";
    els.wizardFileHint.textContent =
      config.accept === ".xlsx" ? "支持 .xlsx 文件" : "支持 .xls / .xlsx 文件";

    els.wizardMonth.replaceChildren();
    for (const month of overview.months) {
      els.wizardMonth.append(new Option(month.label, String(month.id)));
    }
    if (centerState.monthId) {
      els.wizardMonth.value = String(centerState.monthId);
    }

    els.wizardWeekField.classList.toggle(
      "hidden",
      meta.level !== "week"
    );
    fillWizardWeeks();
    renderWizardExtra();
    els.wizardOverlay.classList.remove("hidden");
    refreshWizardDeps();
    updateWizardConfirm();
  }

  function fillWizardWeeks() {
    els.wizardWeek.replaceChildren();
    const monthId = Number(els.wizardMonth.value);
    const weeks = centerState.weekCycles.filter(
      (week) => week.parent_id === monthId
    );
    if (!weeks.length) {
      els.wizardWeek.append(new Option("请先新建小版本", ""));
      els.wizardWeek.disabled = true;
      return;
    }
    els.wizardWeek.disabled = false;
    for (const week of weeks) {
      els.wizardWeek.append(new Option(week.label, String(week.id)));
    }
    const preferred =
      centerState.weekId && weeks.some((week) => week.id === centerState.weekId)
        ? centerState.weekId
        : weeks[0].id;
    els.wizardWeek.value = String(preferred);
  }

  function wizardSelectedCycleId() {
    const meta = CENTER_DATASETS[wizardState.dataset];
    if (!meta) {
      return null;
    }
    if (meta.level === "month") {
      return els.wizardMonth.value ? Number(els.wizardMonth.value) : null;
    }
    return els.wizardWeek.value ? Number(els.wizardWeek.value) : null;
  }

  function selectedMonthCycle() {
    const id = Number(els.wizardMonth.value);
    return (centerState.overview?.months || []).find(
      (month) => month.id === id
    );
  }

  function selectedWeekCycle() {
    const id = Number(els.wizardWeek.value);
    return centerState.weekCycles.find((week) => week.id === id);
  }

  function renderWizardExtra() {
    els.wizardExtra.replaceChildren();
    const dataset = wizardState.dataset;
    if (dataset === "inventory") {
      const week = selectedWeekCycle();
      const label = document.createElement("label");
      label.className = "date-field";
      label.innerHTML = "<span>库存快照日期</span>";
      const input = document.createElement("input");
      input.type = "date";
      input.id = "wizardSnapshotDate";
      input.value = week?.period_end || todayValue();
      label.append(input);
      els.wizardExtra.append(label);
    } else if (dataset === "price") {
      const month = selectedMonthCycle();
      const label = document.createElement("label");
      label.className = "date-field";
      label.innerHTML = "<span>价格归属月份</span>";
      const input = document.createElement("input");
      input.type = "text";
      input.id = "wizardPriceMonth";
      input.readOnly = true;
      input.value = month ? month.period_start.slice(0, 7) : "";
      label.append(input);
      els.wizardExtra.append(label);
    }
  }

  async function refreshWizardDeps() {
    const cycleId = wizardSelectedCycleId();
    wizardState.cycleId = cycleId;
    wizardState.check = null;
    els.wizardDeps.replaceChildren();
    if (!cycleId) {
      const hint = document.createElement("div");
      hint.className = "wizard-deps-title";
      hint.textContent = "请先选择版本周期";
      els.wizardDeps.append(hint);
      updateWizardConfirm();
      return;
    }
    const loading = document.createElement("div");
    loading.className = "wizard-deps-title";
    loading.textContent = "正在检查上游依赖…";
    els.wizardDeps.append(loading);
    try {
      const check = await api("/api/version-center/upload-check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset: wizardState.dataset,
          cycle_id: cycleId,
        }),
      });
      wizardState.check = check;
      renderWizardDeps(check);
    } catch (error) {
      const hint = document.createElement("div");
      hint.className = "wizard-deps-title";
      hint.textContent = error.message;
      els.wizardDeps.replaceChildren(hint);
    }
    updateWizardConfirm();
  }

  function renderWizardDeps(check) {
    els.wizardDeps.replaceChildren();
    const title = document.createElement("div");
    title.className = "wizard-deps-title";
    title.textContent = "上游依赖检查";
    els.wizardDeps.append(title);
    if (!check.items.length) {
      const ok = document.createElement("div");
      ok.className = "wizard-deps-ok";
      ok.textContent = "该数据没有上游依赖，可以直接上传。";
      els.wizardDeps.append(ok);
      return;
    }
    for (const item of check.items) {
      const row = document.createElement("div");
      row.className = "wizard-dep";
      const name = document.createElement("span");
      name.className = "wizard-dep-name";
      name.innerHTML = `${item.label}<span class="dep-chip${item.gate === "hard" ? " is-hard" : ""}">${item.gate === "hard" ? "强依赖" : "弱依赖"}</span>`;
      const status = document.createElement("span");
      status.className = "wizard-dep-status";
      if (item.status === "ready") {
        status.textContent = `已就绪 · ${formatCenterVersion(item.version_key)}`;
      } else if (item.status === "anomaly") {
        status.textContent = "有异常，仍可继续";
        status.classList.add("is-soft");
      } else if (item.gate === "hard") {
        status.textContent = "缺失，必须先上传";
        status.classList.add("is-missing");
      } else {
        status.textContent = "未设置，可继续";
        status.classList.add("is-soft");
      }
      row.append(name, status);
      els.wizardDeps.append(row);
    }
    if (check.hard_missing.length) {
      const hint = document.createElement("div");
      hint.className = "wizard-dep-status is-missing";
      hint.textContent = "请先关闭本窗口，上传上游数据后再回来。";
      els.wizardDeps.append(hint);
    } else if (check.soft_missing.length) {
      const hint = document.createElement("div");
      hint.className = "wizard-dep-status is-soft";
      hint.textContent = "弱依赖未设置，上传后会标记基线不完整。";
      els.wizardDeps.append(hint);
    }
  }

  function updateWizardConfirm() {
    const check = wizardState.check;
    const ready =
      Boolean(wizardState.file) &&
      Boolean(wizardState.cycleId) &&
      Boolean(check?.ok);
    els.wizardConfirm.disabled = !ready;
  }

  function closeUploadWizard() {
    els.wizardOverlay.classList.add("hidden");
    wizardState.dataset = null;
    wizardState.file = null;
    wizardState.cycleId = null;
    wizardState.check = null;
  }

  function showWizardError(message) {
    els.wizardError.textContent = message;
    els.wizardError.classList.remove("hidden");
  }

  async function submitWizardUpload() {
    const dataset = wizardState.dataset;
    const file = wizardState.file;
    const cycleId = wizardState.cycleId;
    if (!dataset || !file || !cycleId) {
      return;
    }
    const config = CENTER_UPLOAD[dataset];
    const meta = CENTER_DATASETS[dataset];
    const formData = new FormData();
    formData.append("file", file, file.name);
    formData.append("cycle_id", String(cycleId));

    if (dataset === "inventory") {
      const dateInput = document.getElementById("wizardSnapshotDate");
      if (!dateInput?.value) {
        showWizardError("请选择库存快照日期");
        return;
      }
      formData.append("snapshot_date", dateInput.value);
    }
    if (dataset === "price") {
      const month = selectedMonthCycle();
      if (!month) {
        showWizardError("请选择价格所属月份");
        return;
      }
      formData.append("price_month", month.period_start.slice(0, 7));
    }

    setUploading(true);
    els.wizardConfirm.disabled = true;
    els.wizardError.classList.add("hidden");
    try {
      const version = await api(config.url, {
        method: "POST",
        body: formData,
      });
      closeUploadWizard();
      const pending = version.pending_rows || 0;
      toast(
        `导入成功：${version.total_rows || 0} 条记录` +
          (pending ? `，其中 ${pending} 条待审核` : "，全部校验通过"),
        "success",
        5200
      );
      if (version.product_point_error) {
        toast(
          `商品积分生成失败：${version.product_point_error}`,
          "error",
          7000
        );
      }
      if (state.module === "center") {
        await loadCenter(centerState.monthId, centerState.weekId);
      } else if (state.module === "points") {
        await loadPointsVersions();
      } else if (state.module === meta.module) {
        await loadVersions();
      }
    } catch (error) {
      if (error.detail?.code === "dependency") {
        const missing = (error.detail.missing || [])
          .map((item) => item.label)
          .join("、");
        showWizardError(
          `${error.message}${missing ? `：${missing}` : ""}`
        );
        refreshWizardDeps();
      } else {
        showWizardError(error.message);
      }
    } finally {
      setUploading(false);
      updateWizardConfirm();
    }
  }

  // ---------- versions ----------

  function renderVersions() {
    els.versionCount.textContent = String(state.versions.length);
    els.versionList.replaceChildren();

    if (!state.versions.length) {
      const empty = document.createElement("div");
      empty.className = "side-empty";
      empty.textContent = "暂无数据版本";
      els.versionList.append(empty);
      return;
    }

    for (const version of state.versions) {
      const item = document.createElement("div");
      item.className = "version-item";
      if (version.id === state.activeVersionId) {
        item.classList.add("active");
      }
      item.tabIndex = 0;
      item.setAttribute("role", "button");
      item.setAttribute(
        "aria-label",
        `查看 ${formatVersion(version.version_key)} 数据版本`
      );

      const top = document.createElement("div");
      top.className = "version-top";

      const time = document.createElement("span");
      time.className = "version-time";
      time.textContent = formatVersion(version.version_key);

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除此版本";
      deleteButton.setAttribute("aria-label", "删除此版本");
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", (event) => {
        event.stopPropagation();
        askDeleteVersion(version);
      });

      top.append(time, deleteButton);

      const file = document.createElement("div");
      file.className = "version-file";
      file.textContent = version.source_filename;
      file.title = version.source_filename;

      const chips = document.createElement("div");
      chips.className = "version-chips";
      chips.append(miniChip(`总 ${version.total_rows}`));
      if (version.pending_rows > 0) {
        chips.append(miniChip(`待审 ${version.pending_rows}`, true));
      }
      if (state.module === "customer") {
        chips.append(miniChip(`区县 ${version.district_count}`));
      } else if (state.module === "archive") {
        chips.append(miniChip(`市场部 ${version.market_dept_count}`));
      } else if (state.module === "inventory") {
        chips.append(miniChip(`库存 ${formatQty(version.total_qty)} 箱`));
      } else if (state.module === "price") {
        chips.append(miniChip(`SKU ${version.sku_count}`));
        if (version.inversion_count > 0) {
          chips.append(miniChip(`倒挂 ${version.inversion_count}`, true));
        }
      } else {
        chips.append(miniChip(`厂家 ${version.manufacturer_count}`));
      }

      item.append(top, file, chips);
      item.addEventListener("click", () => selectVersion(version.id));
      item.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectVersion(version.id);
        }
      });

      els.versionList.append(item);
    }
  }

  function miniChip(text, warn = false) {
    const chip = document.createElement("span");
    chip.className = `mini-chip${warn ? " warn" : ""}`;
    chip.textContent = text;
    return chip;
  }

  function updateHeader(summary) {
    els.versionTitle.textContent = formatVersion(summary.version_key);
    els.versionMeta.textContent =
      `${config().label} · ${summary.source_filename} · ` +
      `上传于 ${summary.uploaded_at} · 共 ${summary.total_rows} 条记录`;
  }

  function clearView() {
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    els.versionTitle.textContent = "数据管理";
    els.versionMeta.textContent =
      `${config().label} · 上传或选择一个数据版本开始查看`;
    els.summaryCards.replaceChildren();
    els.reasonBar.classList.add("hidden");
    els.reasonBar.replaceChildren();
    els.tableBody.replaceChildren();
    els.pageInfo.textContent = "—";
    els.prevPage.disabled = true;
    els.nextPage.disabled = true;
    setControlsEnabled(false);
    setTableEmpty(true, "还没有数据版本", config().emptyText);
  }

  async function loadVersions(selectId = null) {
    const moduleKey = state.module;
    let versions;
    try {
      versions = await api(`${config().apiBase}/versions`);
    } catch (error) {
      toast(`无法读取版本列表：${error.message}`, "error", 6000);
      return;
    }
    if (moduleKey !== state.module) {
      return;
    }

    state.versions = versions;
    renderVersions();

    if (!versions.length) {
      clearView();
      return;
    }

    let targetId = selectId;
    if (!targetId) {
      const stillExists = versions.some(
        (version) => version.id === state.activeVersionId
      );
      targetId = stillExists ? state.activeVersionId : versions[0].id;
    }
    await selectVersion(targetId);
  }

  async function selectVersion(versionId) {
    if (!versionId) {
      return;
    }
    state.activeVersionId = versionId;
    state.page = 1;
    resetFilters(false);

    const version = state.versions.find((item) => item.id === versionId);
    if (version) {
      els.versionTitle.textContent = formatVersion(version.version_key);
      els.versionMeta.textContent =
        `${config().label} · ${version.source_filename} · ` +
        `上传于 ${version.uploaded_at} · 共 ${version.total_rows} 条记录`;
    }

    renderVersions();
    setControlsEnabled(true);
    await reloadCurrent();
  }

  async function reloadCurrent() {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    if (!versionId) {
      return;
    }

    viewSeq += 1;
    const seq = viewSeq;
    setLoading(true);

    try {
      const summary = await api(
        `${config().apiBase}/versions/${versionId}/summary`
      );
      if (
        seq !== viewSeq ||
        moduleKey !== state.module ||
        versionId !== state.activeVersionId
      ) {
        return;
      }
      state.summary = summary;
      renderSummary(summary);
      renderFilterOptions(summary);
      updateHeader(summary);
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    } finally {
      if (seq === viewSeq) {
        setLoading(false);
      }
    }
  }

  // ---------- summary / filters ----------

  function renderSummary(summary) {
    const cards = config().summaryCards(summary);
    els.summaryCards.replaceChildren(
      ...cards.map((card) => {
        const element = document.createElement("div");
        element.className = `summary-card ${card.tone || ""}`.trim();

        const label = document.createElement("span");
        label.className = "summary-label";
        label.textContent = card.label;

        const value = document.createElement("strong");
        value.className = "summary-value";
        value.textContent = String(card.value);

        const hint = document.createElement("span");
        hint.className = "summary-hint";
        hint.textContent = card.hint;

        element.append(label, value, hint);
        return element;
      })
    );

    const reasons = summary.reason_counts || [];
    if (!reasons.length) {
      els.reasonBar.classList.add("hidden");
      els.reasonBar.replaceChildren();
      return;
    }

    els.reasonBar.replaceChildren();
    const label = document.createElement("span");
    label.className = "reason-label";
    label.textContent = "异常类型";
    els.reasonBar.append(label);

    for (const item of reasons) {
      const chip = document.createElement("span");
      chip.className = "reason-chip";
      chip.textContent = `${item.reason} × ${item.count}`;
      els.reasonBar.append(chip);
    }
    els.reasonBar.classList.remove("hidden");
  }

  function renderFilterOptions(summary) {
    els.filterGroup.replaceChildren();

    for (const filter of config().filters) {
      const select = document.createElement("select");
      select.dataset.filterKey = filter.key;
      select.setAttribute("aria-label", filter.label);

      if (filter.options) {
        for (const option of filter.options) {
          const element = document.createElement("option");
          element.value = option.value;
          element.textContent = option.label;
          select.append(element);
        }
      } else {
        const defaultOption = document.createElement("option");
        defaultOption.value = "";
        defaultOption.textContent = filter.label;
        select.append(defaultOption);

        const items = summary?.[filter.optionKey] || [];
        for (const item of items) {
          const option = document.createElement("option");
          option.value = item.name;
          option.textContent = item.name;
          select.append(option);
        }
      }

      const desired = state.filters[filter.key];
      if (
        desired !== undefined &&
        Array.from(select.options).some((option) => option.value === desired)
      ) {
        select.value = desired;
      }

      select.addEventListener("change", () => {
        state.filters[filter.key] = select.value;
        state.page = 1;
        refreshRecordsOnly();
      });
      els.filterGroup.append(select);
    }
  }

  function resetFilters(refresh = true) {
    state.filters = defaultFilters();
    state.page = 1;
    els.searchInput.value = "";
    els.filterGroup.querySelectorAll("select").forEach((select) => {
      const key = select.dataset.filterKey;
      const value = state.filters[key];
      if (Array.from(select.options).some((option) => option.value === value)) {
        select.value = value;
      }
    });
    if (refresh) {
      refreshRecordsOnly();
    }
  }

  // ---------- records / table ----------

  async function loadRecords(seq) {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    const payload = {
      search: state.filters.search,
      sort: state.sort.field,
      order: state.sort.order,
      page: state.page,
      page_size: state.pageSize,
    };
    for (const filter of config().filters) {
      payload[filter.key] = state.filters[filter.key] ?? "";
    }

    const data = await api(config().queryEndpoint(versionId), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (
      seq !== viewSeq ||
      moduleKey !== state.module ||
      versionId !== state.activeVersionId
    ) {
      return null;
    }

    if (data.total > 0 && (state.page - 1) * state.pageSize >= data.total) {
      state.page = Math.max(1, Math.ceil(data.total / state.pageSize));
      return loadRecords(seq);
    }

    state.total = data.total;
    renderTable(data.items);
    renderPagination();
    return data;
  }

  function renderTable(items) {
    els.tableBody.replaceChildren();
    refreshSortMarks();

    if (!items.length) {
      setTableEmpty(
        true,
        "没有匹配的记录",
        "请调整搜索关键词或筛选条件后重试"
      );
      return;
    }

    setTableEmpty(false);
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      fragment.append(renderRow(item));
    }
    els.tableBody.append(fragment);
  }

  function renderRow(item) {
    const tr = document.createElement("tr");
    if (item.review_status === "待审核") {
      tr.classList.add("row-anomaly");
    }
    tr.tabIndex = 0;
    tr.setAttribute("aria-label", "查看记录详情");

    for (const column of config().columns) {
      const td = document.createElement("td");
      if (column.className) {
        td.className = column.className;
      }

      if (column.type === "status") {
        td.append(makeBadge(item));
      } else if (column.type === "chip") {
        const chip = document.createElement("span");
        chip.className = "class-chip";
        chip.textContent = column.format
          ? column.format(item[column.key], item)
          : formatText(item[column.key]);
        td.append(chip);
      } else if (column.type === "delta") {
        const value = item[column.key];
        const span = document.createElement("span");
        span.textContent = column.format
          ? column.format(value, item)
          : formatText(value);
        const numeric = Number(value);
        if (item.is_new && column.key === "delta") {
          span.className = "delta-new";
        } else if (value === null || value === undefined) {
          span.className = "delta-flat";
        } else if (numeric > 0) {
          span.className = "delta-up";
        } else if (numeric < 0) {
          span.className = "delta-down";
        } else {
          span.className = "delta-flat";
        }
        td.append(span);
      } else if (column.type === "price-delta") {
        const value = item[column.key];
        const span = document.createElement("span");
        span.textContent = column.format
          ? column.format(value, item)
          : formatText(value);
        const numeric = Number(value);
        if (value === null || value === undefined) {
          span.className = "price-diff-flat";
        } else if (numeric > 0) {
          span.className = "price-diff-up";
        } else if (numeric < 0) {
          span.className = "price-diff-down";
        } else {
          span.className = "price-diff-flat";
        }
        td.append(span);
      } else if (column.type === "relation") {
        const value = item[column.key];
        const chip = document.createElement("span");
        const className =
          value === "倒挂"
            ? "is-inversion"
            : value === "溢价"
              ? "is-premium"
              : "is-flat";
        chip.className = `relation-chip ${className}`;
        chip.textContent = formatText(value);
        td.append(chip);
      } else {
        const raw = item[column.key];
        td.textContent = column.format
          ? column.format(raw, item)
          : raw === null || raw === undefined || raw === ""
            ? "—"
            : String(raw);
      }
      tr.append(td);
    }

    tr.addEventListener("click", () => openDrawer(item));
    tr.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        openDrawer(item);
      }
    });

    return tr;
  }

  function renderPagination() {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.total === 0) {
      els.pageInfo.textContent = "共 0 条";
    } else {
      els.pageInfo.textContent =
        `共 ${state.total} 条 · 第 ${state.page} / ${totalPages} 页`;
    }
    els.prevPage.disabled = state.page <= 1 || state.total === 0;
    els.nextPage.disabled =
      state.total === 0 || state.page >= totalPages;
  }

  async function refreshRecordsOnly() {
    viewSeq += 1;
    const seq = viewSeq;
    setLoading(true);
    try {
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    } finally {
      if (seq === viewSeq) {
        setLoading(false);
      }
    }
  }

  // ---------- drawer / review ----------

  function detailItem(label, value, options = {}) {
    const wrapper = document.createElement("div");
    wrapper.className = `detail-item${options.wide ? " wide" : ""}`;

    const labelElement = document.createElement("div");
    labelElement.className = "detail-label";
    labelElement.textContent = label;

    const valueElement = document.createElement("div");
    valueElement.className = `detail-value${
      options.mono ? " mono" : ""
    }`.trim();
    valueElement.textContent = value;

    wrapper.append(labelElement, valueElement);
    return wrapper;
  }

  function buildHistoryBox(item) {
    if (config().historyKind === "price") {
      return buildPriceHistoryBox(item.barcode);
    }

    const code = item.code;
    const box = document.createElement("div");
    box.className = "history-box";

    const title = document.createElement("div");
    title.className = "history-title";
    title.textContent = "历史库存趋势";

    const body = document.createElement("div");
    body.className = "history-body";
    body.textContent = "正在加载历史版本…";

    const caption = document.createElement("div");
    caption.className = "history-caption";

    box.append(title, body, caption);

    api(`${config().apiBase}/history?code=${encodeURIComponent(code)}`)
      .then((points) => renderHistory(body, caption, points || []))
      .catch(() => {
        body.textContent = "历史数据加载失败";
      });

    return box;
  }

  function buildPriceHistoryBox(barcode) {
    const box = document.createElement("div");
    box.className = "history-box";

    const title = document.createElement("div");
    title.className = "history-title";
    title.textContent = "历史价格趋势";

    const body = document.createElement("div");
    body.className = "history-body";
    body.textContent = "正在加载历史版本…";

    const caption = document.createElement("div");
    caption.className = "history-caption";

    box.append(title, body, caption);

    api(`${config().apiBase}/history?barcode=${encodeURIComponent(barcode)}`)
      .then((points) => renderPriceHistory(body, caption, points || []))
      .catch(() => {
        body.textContent = "历史数据加载失败";
      });

    return box;
  }

  function renderHistory(body, caption, points) {
    const series = points.filter(
      (point) => point.qty !== null && point.qty !== undefined
    );
    body.replaceChildren();
    caption.textContent = "";

    if (series.length < 2) {
      body.textContent = "暂无可对比的历史版本（至少需要 2 个版本）";
      return;
    }

    const width = 460;
    const height = 78;
    const padX = 10;
    const padY = 12;
    const values = series.map((point) => Number(point.qty));
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;

    const coords = values.map((value, index) => {
      const x = padX + (index * (width - padX * 2)) / (series.length - 1);
      const y =
        height - padY - ((value - min) / span) * (height - padY * 2);
      return [x, y];
    });

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("class", "sparkline");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      `库存从 ${formatQty(values[0])} 箱变化到 ` +
        `${formatQty(values[values.length - 1])} 箱`
    );

    const polyline = document.createElementNS(svgNS, "polyline");
    polyline.setAttribute(
      "points",
      coords.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")
    );
    polyline.setAttribute("fill", "none");
    polyline.setAttribute("stroke", "#2563eb");
    polyline.setAttribute("stroke-width", "2");
    polyline.setAttribute("stroke-linejoin", "round");
    polyline.setAttribute("stroke-linecap", "round");
    svg.append(polyline);

    coords.forEach(([x, y], index) => {
      const circle = document.createElementNS(svgNS, "circle");
      circle.setAttribute("cx", x.toFixed(1));
      circle.setAttribute("cy", y.toFixed(1));
      circle.setAttribute("r", index === coords.length - 1 ? "3.2" : "2.2");
      circle.setAttribute(
        "fill",
        index === coords.length - 1 ? "#1d4ed8" : "#93c5fd"
      );
      const pointTitle = document.createElementNS(svgNS, "title");
      pointTitle.textContent =
        `${series[index].version_key}：${formatQty(values[index])} 箱`;
      circle.append(pointTitle);
      svg.append(circle);
    });

    body.append(svg);

    const first = series[0];
    const last = series[series.length - 1];
    caption.textContent =
      `${first.version_key} ${formatQty(values[0])} 箱 → ` +
      `${last.version_key} ${formatQty(values[values.length - 1])} 箱 · ` +
      `共 ${series.length} 个版本 · 最低 ${formatQty(min)} / ` +
      `最高 ${formatQty(max)}`;
  }

  function renderPriceHistory(body, caption, points) {
    const series = points.filter(
      (point) =>
        point.market_retail_price !== null &&
        point.market_retail_price !== undefined &&
        point.market_circulation_price !== null &&
        point.market_circulation_price !== undefined
    );
    body.replaceChildren();
    caption.textContent = "";

    if (series.length < 2) {
      body.textContent = "暂无可对比的历史版本（至少需要 2 个月）";
      return;
    }

    const width = 460;
    const height = 96;
    const padX = 10;
    const padY = 12;
    const retailValues = series.map((point) =>
      Number(point.market_retail_price)
    );
    const circulationValues = series.map((point) =>
      Number(point.market_circulation_price)
    );
    const allValues = [...retailValues, ...circulationValues];
    const min = Math.min(...allValues);
    const max = Math.max(...allValues);
    const span = max - min || 1;

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("class", "sparkline");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      `零售价 ${formatPrice(retailValues[0])} 至 ` +
        `${formatPrice(retailValues[retailValues.length - 1])}，` +
        `流通价 ${formatPrice(circulationValues[0])} 至 ` +
        `${formatPrice(circulationValues[circulationValues.length - 1])}`
    );

    const xAt = (index) =>
      padX + (index * (width - padX * 2)) / (series.length - 1);
    const yAt = (value) =>
      height - padY - ((value - min) / span) * (height - padY * 2);

    const drawSeries = (values, color, lastColor, label) => {
      const points = values.map((value, index) => [
        xAt(index),
        yAt(value),
      ]);
      const polyline = document.createElementNS(svgNS, "polyline");
      polyline.setAttribute(
        "points",
        points
          .map(
            ([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`
          )
          .join(" ")
      );
      polyline.setAttribute("fill", "none");
      polyline.setAttribute("stroke", color);
      polyline.setAttribute("stroke-width", "2");
      polyline.setAttribute("stroke-linejoin", "round");
      polyline.setAttribute("stroke-linecap", "round");
      svg.append(polyline);

      points.forEach(([x, y], index) => {
        const circle = document.createElementNS(svgNS, "circle");
        circle.setAttribute("cx", x.toFixed(1));
        circle.setAttribute("cy", y.toFixed(1));
        circle.setAttribute(
          "r",
          index === points.length - 1 ? "3.2" : "2.2"
        );
        circle.setAttribute(
          "fill",
          index === points.length - 1 ? lastColor : color
        );
        const pointTitle = document.createElementNS(svgNS, "title");
        pointTitle.textContent =
          `${series[index].version_key} ${label} ` +
          `${formatPrice(values[index])}`;
        circle.append(pointTitle);
        svg.append(circle);
      });
    };

    drawSeries(retailValues, "#2563eb", "#1d4ed8", "零售价");
    drawSeries(circulationValues, "#f59e0b", "#b45309", "流通价");
    body.append(svg);

    const legend = document.createElement("div");
    legend.className = "history-legend";
    for (const [color, label] of [
      ["#2563eb", "当月零售价"],
      ["#f59e0b", "当月流通价"],
    ]) {
      const item = document.createElement("span");
      item.className = "history-legend-item";
      const dot = document.createElement("span");
      dot.className = "history-legend-dot";
      dot.style.background = color;
      item.append(dot, document.createTextNode(label));
      legend.append(item);
    }
    body.append(legend);

    const first = series[0];
    const last = series[series.length - 1];
    caption.textContent =
      `${first.version_key} → ${last.version_key} · ` +
      `共 ${series.length} 个月 · 最新零售 ` +
      `${formatPrice(last.market_retail_price)} / 流通 ` +
      `${formatPrice(last.market_circulation_price)}`;
  }

  function openDrawer(item) {
    els.drawerTitle.textContent = config().titleOf(item);
    els.drawerSubtitle.textContent = config().subtitleOf(item);

    els.drawerBody.replaceChildren();

    const grid = document.createElement("div");
    grid.className = "detail-grid";
    for (const field of config().detailFields(item)) {
      grid.append(
        detailItem(field.label, field.value, {
          mono: field.mono,
          wide: field.wide,
        })
      );
    }

    const anomalyBox = document.createElement("div");
    anomalyBox.className = "anomaly-box";

    const title = document.createElement("div");
    title.className = "anomaly-title";

    const note = document.createElement("p");
    note.className = "anomaly-note";

    const actions = document.createElement("div");
    actions.className = "drawer-actions";

    if (item.review_status === "待审核") {
      title.textContent = "待审核异常";
      const list = document.createElement("ul");
      list.className = "anomaly-list";
      for (const reason of (item.anomaly_reasons || "").split("；")) {
        if (!reason.trim()) {
          continue;
        }
        const li = document.createElement("li");
        li.textContent = reason.trim();
        list.append(li);
      }
      note.textContent =
        "请核对原始数据；确认该记录无误后，可将其异常标记排除，恢复为正常数据。";

      const clearButton = document.createElement("button");
      clearButton.type = "button";
      clearButton.className = "btn btn-primary";
      clearButton.textContent = "排除异常（确认无误）";
      clearButton.addEventListener("click", () => reviewItem(item, "clear"));

      anomalyBox.append(title, list, note);
      actions.append(clearButton);
    } else if (item.anomaly_cleared) {
      anomalyBox.classList.add("is-clear");
      title.textContent = "数据正常";
      note.textContent =
        "该记录曾标记异常，已由人工审核确认并排除，当前按正常数据展示。";

      const details = document.createElement("details");
      details.className = "audit-details";
      const summary = document.createElement("summary");
      summary.textContent = "查看原始异常原因";
      const list = document.createElement("ul");
      list.className = "anomaly-list";
      for (const reason of (item.anomaly_reasons || "").split("；")) {
        if (!reason.trim()) {
          continue;
        }
        const li = document.createElement("li");
        li.textContent = reason.trim();
        list.append(li);
      }
      details.append(summary, list);

      const restoreButton = document.createElement("button");
      restoreButton.type = "button";
      restoreButton.className = "btn btn-ghost";
      restoreButton.textContent = "恢复异常";
      restoreButton.addEventListener("click", () =>
        reviewItem(item, "restore")
      );

      anomalyBox.append(title, note, details);
      actions.append(restoreButton);
    } else {
      anomalyBox.classList.add("is-clear");
      title.textContent = "数据正常";
      note.textContent = "该记录没有异常标记。";
      anomalyBox.append(title, note);
    }

    if (actions.childElementCount > 0) {
      anomalyBox.append(actions);
    }

    els.drawerBody.append(grid);
    if (config().history && (item.code || item.barcode)) {
      els.drawerBody.append(buildHistoryBox(item));
    }
    els.drawerBody.append(anomalyBox);
    els.drawerOverlay.classList.remove("hidden");
    els.drawerClose.focus();
  }

  function closeDrawer() {
    els.drawerOverlay.classList.add("hidden");
    els.drawerBody.replaceChildren();
  }

  async function reviewItem(item, action) {
    setLoading(true);
    try {
      await api(config().reviewEndpoint(item.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      });
      toast(
        action === "clear"
          ? "已排除异常，该记录已恢复为正常数据"
          : "已恢复异常标记",
        "success"
      );
      closeDrawer();
      await refreshAfterReview();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  async function refreshAfterReview() {
    const versionId = state.activeVersionId;
    const moduleKey = state.module;
    if (!versionId) {
      return;
    }
    viewSeq += 1;
    const seq = viewSeq;

    try {
      const [summary, versions] = await Promise.all([
        api(`${config().apiBase}/versions/${versionId}/summary`),
        api(`${config().apiBase}/versions`),
      ]);
      if (
        seq !== viewSeq ||
        moduleKey !== state.module ||
        versionId !== state.activeVersionId
      ) {
        return;
      }
      state.summary = summary;
      state.versions = versions;
      renderSummary(summary);
      renderVersions();
      renderFilterOptions(summary);
      await loadRecords(seq);
    } catch (error) {
      if (seq === viewSeq) {
        toast(error.message, "error", 6000);
      }
    }
  }

  // ---------- confirm dialogs ----------

  function openConfirm({
    title,
    text,
    confirmLabel = "确认",
    danger = true,
    action,
  }) {
    confirmAction = action;
    els.confirmTitle.textContent = title;
    els.confirmText.textContent = text;
    els.confirmDelete.textContent = confirmLabel;
    els.confirmDelete.className = danger ? "btn btn-danger" : "btn btn-primary";
    els.confirmOverlay.classList.remove("hidden");
    els.confirmDelete.focus();
  }

  function closeConfirm() {
    els.confirmOverlay.classList.add("hidden");
    confirmAction = null;
  }

  async function handleConfirm() {
    const action = confirmAction;
    if (!action) {
      return;
    }
    closeConfirm();
    await action();
  }

  // ---------- delete ----------

  function askDeleteVersion(version) {
    openConfirm({
      title: "删除数据版本",
      text:
        `将删除 ${formatVersion(version.version_key)} 版本的` +
        `全部 ${version.total_rows} 条${config().label}数据，删除后无法恢复。`,
      confirmLabel: "确认删除",
      danger: true,
      action: () => deleteVersion(version),
    });
  }

  async function deleteVersion(version) {
    setLoading(true);
    try {
      await api(`${config().apiBase}/versions/${version.id}`, {
        method: "DELETE",
      });
      toast("数据版本已删除", "success");
      if (state.activeVersionId === version.id) {
        state.activeVersionId = null;
      }
      await loadVersions();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  // ---------- upload ----------

  function todayValue() {
    const now = new Date();
    const year = now.getFullYear();
    const month = String(now.getMonth() + 1).padStart(2, "0");
    const day = String(now.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  }

  function openDateModal(file) {
    pendingUploadFile = file;
    els.dateInput.value = todayValue();
    els.dateOverlay.classList.remove("hidden");
    els.dateConfirm.focus();
  }

  function closeDateModal() {
    els.dateOverlay.classList.add("hidden");
    pendingUploadFile = null;
  }

  function confirmDateUpload() {
    const file = pendingUploadFile;
    const date = els.dateInput.value;
    if (!file) {
      closeDateModal();
      return;
    }
    if (!date) {
      toast("请选择本次库存版本日期", "error", 4000);
      return;
    }
    closeDateModal();
    doUpload(file, date);
  }

  function openMonthModal(file, info) {
    pendingPriceFile = file;
    els.monthInput.value = info.suggested_month || "";

    const detected = info.detected_month_label;
    els.monthText.textContent = detected
      ? `已从文件名识别到「${detected}」，请确认价格归属年份和月份。` +
        "默认年份按文件修改时间推断，可手动修改。"
      : "未从文件名识别到月份，请手动选择价格归属月份。";

    els.monthSummary.textContent =
      `格式校验通过：${info.total_rows} 条记录 · ` +
      `${info.sku_count} 个 SKU · ` +
      `${info.manufacturer_count} 家工业企业` +
      (info.pending_rows
        ? ` · ${info.pending_rows} 条待审核异常`
        : "");

    const warnings = info.warnings || [];
    if (warnings.length) {
      els.monthWarnings.textContent = warnings.join("；");
      els.monthWarnings.classList.remove("hidden");
    } else {
      els.monthWarnings.textContent = "";
      els.monthWarnings.classList.add("hidden");
    }

    els.monthOverlay.classList.remove("hidden");
    els.monthConfirm.focus();
  }

  function closeMonthModal() {
    els.monthOverlay.classList.add("hidden");
    pendingPriceFile = null;
  }

  function confirmMonthUpload() {
    const file = pendingPriceFile;
    const month = els.monthInput.value;
    if (!file) {
      closeMonthModal();
      return;
    }
    if (!month) {
      toast("请选择价格归属月份", "error", 4000);
      return;
    }
    closeMonthModal();
    doUpload(file, null, month);
  }

  async function inspectPriceFile(file) {
    pendingPriceFile = file;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file, file.name);
    if (file.lastModified) {
      formData.append(
        "file_modified",
        new Date(file.lastModified).toISOString()
      );
    }

    try {
      const info = await api(config().inspectEndpoint, {
        method: "POST",
        body: formData,
      });
      if (state.module !== "price") {
        return;
      }
      openMonthModal(file, info);
    } catch (error) {
      pendingPriceFile = null;
      toast(error.message, "error", 8000);
    } finally {
      setUploading(false);
      els.fileInput.value = "";
    }
  }

  function handleFileSelected(file) {
    if (!file) {
      return;
    }
    const extensions = config().fileExtensions || [".xlsx"];
    const lower = file.name.toLowerCase();
    if (!extensions.some((extension) => lower.endsWith(extension))) {
      toast(
        config().needsMonth
          ? "仅支持 .xls 或 .xlsx 文件"
          : "仅支持 .xlsx 文件，请先将文件另存为 Excel 2007+ 格式",
        "error",
        6000
      );
      return;
    }
    if (config().needsMonth) {
      inspectPriceFile(file);
      return;
    }
    if (config().needsDate) {
      openDateModal(file);
      return;
    }
    doUpload(file);
  }

  async function doUpload(file, snapshotDate, priceMonth) {
    const moduleKey = state.module;
    setUploading(true);
    const formData = new FormData();
    formData.append("file", file, file.name);
    if (snapshotDate) {
      formData.append("snapshot_date", snapshotDate);
    }
    if (priceMonth) {
      formData.append("price_month", priceMonth);
    }

    try {
      const version = await api(config().uploadEndpoint, {
        method: "POST",
        body: formData,
      });
      if (moduleKey !== state.module) {
        return;
      }
      const pending = version.pending_rows;
      toast(
        `导入成功：${version.total_rows} 条记录` +
          (pending ? `，其中 ${pending} 条待审核` : "，全部校验通过"),
        "success",
        5200
      );
      if (version.product_point_error) {
        toast(
          `价格已导入，但商品积分生成失败：${version.product_point_error}`,
          "error",
          8000
        );
      }
      state.activeVersionId = version.id;
      await loadVersions(version.id);
    } catch (error) {
      toast(error.message, "error", 8000);
    } finally {
      setUploading(false);
      els.fileInput.value = "";
    }
  }

  // ---------- settings / point ranges ----------

  function sameBoundaries(left, right) {
    if (!Array.isArray(left) || !Array.isArray(right)) {
      return false;
    }
    if (left.length !== right.length) {
      return false;
    }
    return left.every((value, index) => value === right[index]);
  }

  function validateBoundaries(boundaries) {
    if (!boundaries.length) {
      return "至少保留一个积分区间";
    }
    if (boundaries.length > 100) {
      return "积分区间数量不能超过 100 个";
    }
    for (const value of boundaries) {
      if (!Number.isInteger(value) || value < 0) {
        return "分界点必须为大于等于 0 的整数";
      }
    }
    if (boundaries[0] !== 0) {
      return "第一个分界点必须为 0";
    }
    for (let index = 1; index < boundaries.length; index += 1) {
      if (boundaries[index] <= boundaries[index - 1]) {
        return "分界点必须严格递增，不能重复";
      }
    }
    return "";
  }

  function readBoundaryInput(input, fallback) {
    const raw = input.value.trim();
    if (!raw) {
      toast("分界点不能为空", "error", 3600);
      input.value = String(fallback);
      return null;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value < 0) {
      toast("分界点必须为大于等于 0 的整数", "error", 4200);
      input.value = String(fallback);
      return null;
    }
    return value;
  }

  function describeBoundaryChanges(before, after) {
    const beforeSet = new Set(before);
    const afterSet = new Set(after);
    const added = after.filter((value) => !beforeSet.has(value));
    const removed = before.filter((value) => !afterSet.has(value));
    const parts = [];
    if (added.length) {
      parts.push(`新增分界点 ${added.join("、")}`);
    }
    if (removed.length) {
      parts.push(`删除分界点 ${removed.join("、")}`);
    }
    return parts.length ? parts.join("；") : "调整分界点";
  }

  function renderPointRangeMeta() {
    const current = settingsState.current;
    if (!current) {
      els.pointRangeCurrent.textContent = "当前方案：—";
      return;
    }
    const tags = [current.plan_date];
    if (current.plan_date === settingsState.today) {
      tags.push("今天");
    }
    if (current.plan_date === settingsState.defaultPlanDate) {
      tags.push("默认");
    }
    els.pointRangeCurrent.textContent =
      `当前方案：${tags.join(" · ")} · 共 ${current.segment_count} 段 · ` +
      "按当前可用积分划分";
  }

  function renderPointRangeTable() {
    els.pointRangeBody.replaceChildren();
    const draft = settingsState.draft;

    draft.forEach((lower, index) => {
      const tr = document.createElement("tr");

      const seqCell = document.createElement("td");
      seqCell.className = "settings-seq";
      seqCell.textContent = String(index + 1);
      tr.append(seqCell);

      const lowerCell = document.createElement("td");
      const lowerInput = document.createElement("input");
      lowerInput.type = "number";
      lowerInput.min = "0";
      lowerInput.step = "1";
      lowerInput.value = String(lower);
      lowerInput.disabled = index === 0 || settingsState.saving;
      lowerInput.setAttribute("aria-label", `第 ${index + 1} 区间下限`);
      lowerInput.addEventListener("change", () => {
        const value = readBoundaryInput(lowerInput, settingsState.draft[index]);
        if (value === null) {
          return;
        }
        settingsState.draft[index] = value;
        settingsState.draft.sort((left, right) => left - right);
        renderPointRangeTable();
        updatePointRangeState();
      });
      lowerCell.append(lowerInput);
      tr.append(lowerCell);

      const upperCell = document.createElement("td");
      const upperInput = document.createElement("input");
      upperInput.type = "number";
      upperInput.min = "0";
      upperInput.step = "1";
      const upper =
        index + 1 < draft.length ? draft[index + 1] : null;
      if (upper === null) {
        upperInput.value = "";
        upperInput.placeholder = "不限";
        upperInput.disabled = true;
      } else {
        upperInput.value = String(upper);
        upperInput.disabled = settingsState.saving;
        upperInput.addEventListener("change", () => {
          const value = readBoundaryInput(
            upperInput,
            settingsState.draft[index + 1]
          );
          if (value === null) {
            return;
          }
          settingsState.draft[index + 1] = value;
          settingsState.draft.sort((left, right) => left - right);
          renderPointRangeTable();
          updatePointRangeState();
        });
      }
      upperInput.setAttribute("aria-label", `第 ${index + 1} 区间上限`);
      upperCell.append(upperInput);
      tr.append(upperCell);

      const actionCell = document.createElement("td");
      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "btn btn-ghost btn-small";
      deleteButton.textContent = "删除";
      deleteButton.disabled =
        index === 0 || draft.length <= 1 || settingsState.saving;
      deleteButton.title =
        index === 0
          ? "首段下限固定为 0，不能删除首段"
          : "删除后与相邻区间合并";
      deleteButton.addEventListener("click", () => {
        settingsState.draft.splice(index, 1);
        renderPointRangeTable();
        updatePointRangeState();
      });
      actionCell.append(deleteButton);
      tr.append(actionCell);

      els.pointRangeBody.append(tr);
    });
  }

  function renderPointRangeHistory() {
    const versions = settingsState.versions || [];
    els.pointRangeHistoryCount.textContent = String(versions.length);
    els.pointRangeHistory.replaceChildren();

    if (!versions.length) {
      const empty = document.createElement("div");
      empty.className = "settings-history-meta";
      empty.textContent = "暂无方案版本";
      els.pointRangeHistory.append(empty);
      return;
    }

    const currentId = settingsState.current?.id;
    for (const version of versions) {
      const item = document.createElement("div");
      item.className = "settings-history-item";
      if (version.id === currentId) {
        item.classList.add("active");
      }
      item.title = (version.ranges || [])
        .map((range) =>
          range.upper === null
            ? `≥${range.lower}`
            : `[${range.lower}, ${range.upper})`
        )
        .join("  ");

      const date = document.createElement("div");
      date.className = "settings-history-date";
      date.append(document.createTextNode(version.plan_date));
      if (version.is_today) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "今天";
        date.append(chip);
      }
      if (version.plan_date === settingsState.defaultPlanDate) {
        const chip = document.createElement("span");
        chip.className = "mini-chip";
        chip.textContent = "默认";
        date.append(chip);
      }

      const meta = document.createElement("div");
      meta.className = "settings-history-meta";
      const saveText =
        version.revision > 1
          ? `第 ${version.revision} 次保存`
          : "首次保存";
      meta.textContent =
        `${version.segment_count} 段 · ${saveText} · ` +
        `更新于 ${version.updated_at}`;

      item.append(date, meta);
      els.pointRangeHistory.append(item);
    }
  }

  function updatePointRangeState() {
    const current = settingsState.current;
    const dirty = current
      ? !sameBoundaries(settingsState.draft, current.boundaries)
      : true;
    const error = validateBoundaries(settingsState.draft);
    settingsState.error = error;

    const canSave =
      settingsState.loaded &&
      Boolean(current) &&
      dirty &&
      !error &&
      !settingsState.saving;
    els.pointRangeSave.disabled = !canSave;
    els.pointRangeReset.disabled =
      !current || !dirty || settingsState.saving;
    els.pointRangeAdd.disabled =
      settingsState.saving || settingsState.draft.length >= 100;
    els.pointRangeNewValue.disabled = els.pointRangeAdd.disabled;

    els.pointRangeError.textContent = error;
    els.pointRangeError.classList.toggle("hidden", !error);

    if (!settingsState.loaded || !current) {
      els.pointRangeStatus.textContent = "方案尚未加载";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = "方案尚未加载";
      return;
    }

    if (error) {
      els.pointRangeStatus.textContent = "存在校验错误";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = error;
    } else if (!dirty) {
      els.pointRangeStatus.textContent = "与当前方案一致，无需保存";
      els.pointRangeStatus.classList.remove("is-dirty");
      els.pointRangeSave.title = "与当前方案一致，无需保存";
    } else {
      els.pointRangeStatus.textContent = "有未保存的修改";
      els.pointRangeStatus.classList.add("is-dirty");
      els.pointRangeSave.title = `保存为 ${settingsState.today} 方案`;
    }
  }

  async function loadPointRanges() {
    settingsState.loaded = false;
    setLoading(true);
    try {
      const data = await api("/api/settings/point-ranges");
      settingsState.today = data.today;
      settingsState.defaultPlanDate = data.default_plan_date;
      settingsState.current = data.current;
      settingsState.versions = data.versions || [];
      settingsState.draft = data.current
        ? data.current.boundaries.slice()
        : [];
      settingsState.error = "";
      settingsState.loaded = true;
    } catch (error) {
      toast(`无法读取积分区间方案：${error.message}`, "error", 6000);
      settingsState.current = null;
      settingsState.versions = [];
      settingsState.draft = [];
    } finally {
      els.pointRangeNewValue.value = "";
      renderPointRangeTable();
      renderPointRangeMeta();
      renderPointRangeHistory();
      updatePointRangeState();
      setLoading(false);
    }
  }

  function settingsHasUnsavedChanges() {
    if (
      !settingsState.active ||
      !settingsState.loaded ||
      !settingsState.current
    ) {
      return false;
    }
    return !sameBoundaries(
      settingsState.draft,
      settingsState.current.boundaries
    );
  }

  async function enterSettings() {
    if (settingsState.active) {
      return;
    }
    settingsState.active = true;
    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();

    els.settingsView.classList.remove("hidden");
    els.centerView.classList.add("hidden");
    els.pointsView.classList.add("hidden");
    els.summaryCards.classList.add("hidden");
    els.reasonBar.classList.add("hidden");
    els.dataToolbar.classList.add("hidden");
    els.tablePanel.classList.add("hidden");
    els.exportBtn.classList.add("hidden");
    els.uploadTrigger.classList.add("hidden");
    els.versionSection.classList.add("hidden");
    els.settingsButton.classList.add("active");

    els.versionTitle.textContent = "系统设置";
    els.versionMeta.textContent =
      "积分区间配置 · 按当前可用积分划分 · 本期仅保存方案，不影响客户数据";
    document.title = "系统设置 · 数据管理";

    await loadPointRanges();
  }

  function exitSettings() {
    if (!settingsState.active) {
      return;
    }
    settingsState.active = false;

    els.settingsView.classList.add("hidden");
    const isPoints = state.module === "points";
    const isCenter = state.module === "center";
    els.centerView.classList.toggle("hidden", !isCenter);
    els.pointsView.classList.toggle("hidden", !isPoints);
    els.summaryCards.classList.toggle("hidden", isPoints || isCenter);
    els.dataToolbar.classList.toggle("hidden", isPoints || isCenter);
    els.tablePanel.classList.toggle("hidden", isPoints || isCenter);
    els.exportBtn.classList.toggle("hidden", isCenter);
    els.uploadTrigger.classList.toggle("hidden", isPoints || isCenter);
    els.versionSection.classList.toggle("hidden", isCenter);
    els.settingsButton.classList.remove("active");

    if (isCenter) {
      els.versionTitle.textContent = "版本中心";
      els.versionMeta.textContent =
        "按周期组织所有数据版本 · 先完成月度基线，再更新本周数据";
      document.title = "版本中心 · 数据管理";
      return;
    }

    if (isPoints && pointsState.tab === "incentive" && incentiveState.detail) {
      updateIncentiveHeader();
      updateIncentiveSummary();
      updateIncentiveControls();
      renderIncentiveNotice();
    } else if (isPoints && pointsState.detail) {
      updatePointsHeader();
      updatePointsSummary();
      updatePointsControls();
      renderPointsNotice();
    } else if (state.summary) {
      renderSummary(state.summary);
      updateHeader(state.summary);
    } else {
      els.versionTitle.textContent = "数据管理";
      els.versionMeta.textContent =
        `${config().label} · 上传或选择一个数据版本开始查看`;
      els.reasonBar.classList.add("hidden");
      els.reasonBar.replaceChildren();
    }
    document.title = `${config().label} · 数据管理`;
  }

  function askSavePointRanges() {
    if (els.pointRangeSave.disabled || !settingsState.current) {
      return;
    }
    const error = validateBoundaries(settingsState.draft);
    if (error) {
      toast(error, "error", 4200);
      return;
    }
    if (!settingsHasUnsavedChanges()) {
      return;
    }

    const current = settingsState.current;
    const existsToday = current.plan_date === settingsState.today;
    const parts = [
      `方案日期：${settingsState.today}（今天）`,
      `区间数量：${settingsState.draft.length} 段`,
      `当前方案：${current.plan_date}`,
      describeBoundaryChanges(current.boundaries, settingsState.draft),
      existsToday
        ? "今天已有方案版本，本次保存将覆盖该版本"
        : "本次将创建今天的新方案版本",
    ];

    openConfirm({
      title: "保存积分区间方案",
      text: `${parts.join("；")}。`,
      confirmLabel: "确认保存",
      danger: false,
      action: savePointRanges,
    });
  }

  async function savePointRanges() {
    if (settingsState.saving || !settingsState.current) {
      return;
    }
    settingsState.saving = true;
    renderPointRangeTable();
    updatePointRangeState();
    setLoading(true);

    try {
      const saved = await api("/api/settings/point-ranges/versions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          boundaries: settingsState.draft,
          base_version_id: settingsState.current.id,
          base_revision: settingsState.current.revision,
        }),
      });
      toast(
        `积分区间方案已保存：${saved.plan_date}`,
        "success",
        4200
      );
      await loadPointRanges();
    } catch (error) {
      const message = error.message || "保存失败";
      if (message.includes("一致") || message.includes("更新")) {
        toast(message, message.includes("一致") ? "success" : "error", 6000);
        await loadPointRanges();
      } else {
        toast(message, "error", 6000);
      }
    } finally {
      settingsState.saving = false;
      setLoading(false);
      renderPointRangeTable();
      updatePointRangeState();
    }
  }

  function resetPointRanges() {
    if (!settingsState.current || settingsState.saving) {
      return;
    }
    if (!settingsHasUnsavedChanges()) {
      return;
    }
    settingsState.draft = settingsState.current.boundaries.slice();
    settingsState.error = "";
    els.pointRangeNewValue.value = "";
    renderPointRangeTable();
    updatePointRangeState();
    toast("已恢复到当前方案", "success", 2600);
  }

  function addPointRange() {
    if (settingsState.saving) {
      return;
    }
    const raw = els.pointRangeNewValue.value.trim();
    if (!raw) {
      toast("请输入新的分界点", "error", 3600);
      return;
    }
    const value = Number(raw);
    if (!Number.isInteger(value) || value <= 0) {
      toast("分界点必须为大于 0 的整数", "error", 4200);
      return;
    }
    if (settingsState.draft.includes(value)) {
      toast("该分界点已存在，请勿重复添加", "error", 4200);
      return;
    }
    if (settingsState.draft.length >= 100) {
      toast("积分区间数量不能超过 100 个", "error", 4200);
      return;
    }
    settingsState.draft.push(value);
    settingsState.draft.sort((left, right) => left - right);
    els.pointRangeNewValue.value = "";
    renderPointRangeTable();
    updatePointRangeState();
    toast(`已新增分界点 ${value}，保存后生效`, "success", 3000);
  }

  // ---------- product points ----------

  let pointsSearchTimer = null;

  function pointsHasUnsavedChanges() {
    if (state.module !== "points") {
      return false;
    }
    return (
      (pointsState.dirty && !pointsState.readOnly) ||
      (incentiveState.dirty && !incentiveState.readOnly)
    );
  }

  function renderPointsTabs() {
    const isIncentive = pointsState.tab === "incentive";
    els.pointsTabNurture.classList.toggle("active", !isIncentive);
    els.pointsTabIncentive.classList.toggle("active", isIncentive);
    els.pointsTabNurture.setAttribute(
      "aria-selected",
      isIncentive ? "false" : "true"
    );
    els.pointsTabIncentive.setAttribute(
      "aria-selected",
      isIncentive ? "true" : "false"
    );
    els.nurturePointsPane.classList.toggle("hidden", isIncentive);
    els.incentivePointsPane.classList.toggle("hidden", !isIncentive);
  }

  async function switchPointsTab(tab, options = {}) {
    if (tab === pointsState.tab) {
      return;
    }
    if (
      !options.force &&
      guardPointsDirty(() => switchPointsTab(tab, { force: true }))
    ) {
      return;
    }
    if (pointsState.tab === "nurture") {
      pointsState.dirty = false;
    } else {
      incentiveState.dirty = false;
    }
    pointsState.tab = tab;
    renderPointsTabs();
    if (!pointsState.activeVersionId) {
      return;
    }
    if (tab === "incentive") {
      await loadIncentiveVersionData(pointsState.activeVersionId);
    } else {
      await loadNurtureVersionData(pointsState.activeVersionId);
    }
  }

  function guardPointsDirty(action) {
    if (!pointsHasUnsavedChanges()) {
      return false;
    }
    openConfirm({
      title: "放弃未保存的修改？",
      text: "当前本期积分有未保存的修改，继续操作将丢失这些修改。",
      confirmLabel: "放弃修改",
      danger: true,
      action,
    });
    return true;
  }

  async function loadPointsCycleOptions() {
    try {
      const weeks = await api("/api/version-center/cycles?level=week");
      pointsState.weekCycles = weeks;
      renderPointsCycleOptions(
        pointsState.detail?.version?.cycle_id || null
      );
    } catch (error) {
      els.pointsCycleSelect.replaceChildren(
        new Option("周度版本读取失败", "")
      );
      els.pointsCycleSelect.disabled = true;
      pointsState.weekCycles = [];
      pointsState.cycleId = null;
    }
  }

  function renderPointsCycleOptions(monthCycleId = null) {
    const weeks = pointsState.weekCycles.filter(
      (week) => !monthCycleId || week.parent_id === monthCycleId
    );
    els.pointsCycleSelect.replaceChildren();
    if (!weeks.length) {
      els.pointsCycleSelect.append(
        new Option(
          monthCycleId
            ? "本月暂无小版本，请到版本中心新建"
            : "请先在版本中心新建小版本",
          ""
        )
      );
      els.pointsCycleSelect.disabled = true;
      pointsState.cycleId = null;
      return;
    }
    els.pointsCycleSelect.disabled = false;
    for (const week of weeks) {
      els.pointsCycleSelect.append(
        new Option(
          `${week.label}（${week.period_start} ~ ${week.period_end}）`,
          String(week.id)
        )
      );
    }
    let preferred = pointsState.cycleId;
    if (!weeks.some((week) => week.id === preferred)) {
      preferred =
        centerState.weekId &&
        weeks.some((week) => week.id === centerState.weekId)
          ? centerState.weekId
          : weeks[0].id;
    }
    els.pointsCycleSelect.value = String(preferred);
    pointsState.cycleId = preferred;
  }

  async function switchPointsCycle(week) {
    if (!week) {
      return;
    }
    pointsState.cycleId = week.id;
    els.pointsCycleSelect.value = String(week.id);
    if (pointsState.activeVersionId && pointsState.tab === "nurture") {
      await loadNurtureVersionData(
        pointsState.activeVersionId,
        week.period_end
      );
    }
    const option = els.pointsCycleSelect.selectedOptions[0];
    if (option) {
      toast(`已切换到 ${option.textContent}`, "success", 2600);
    }
  }

  async function activatePointsModule() {
    if (state.module === "points" && state.initialized) {
      return;
    }
    state.module = "points";
    state.initialized = true;
    state.versions = [];
    state.activeVersionId = null;
    state.summary = null;
    state.total = 0;
    state.page = 1;
    viewSeq += 1;

    closeDrawer();
    closeConfirm();
    closeDateModal();
    closeMonthModal();

    pointsState.activeVersionId = null;
    pointsState.detail = null;
    pointsState.entries = [];
    pointsState.filtered = [];
    pointsState.selection.clear();
    pointsState.readOnly = false;
    pointsState.mode = "draft";
    pointsState.currentSmallVersion = null;
    pointsState.dirty = false;
    pointsState.page = 1;
    pointsState.tab = "nurture";
    pointsState.cycleId = null;
    pointsState.filters = {
      search: "",
      manufacturer: "",
      price_class: "",
      price_subclass: "",
      inversion: false,
    };
    incentiveState.detail = null;
    incentiveState.periods = [];
    incentiveState.period = null;
    incentiveState.entries = [];
    incentiveState.filtered = [];
    incentiveState.selection.clear();
    incentiveState.readOnly = true;
    incentiveState.dirty = false;
    incentiveState.page = 1;
    incentiveState.filters = {
      search: "",
      manufacturer: "",
      price_class: "",
      price_subclass: "",
      positiveOnly: false,
    };

    await loadPointsCycleOptions();
    updateModuleUI();
    renderPointsTabs();
    clearPointsView();
    await loadPointsVersions();
  }

  function clearPointsView() {
    els.versionTitle.textContent = "培育商品积分";
    els.versionMeta.textContent = "请选择一个商品积分大版本";
    els.pointsSummary.replaceChildren();
    els.pointsHeadRow.replaceChildren();
    els.pointsBody.replaceChildren();
    els.pointsFilterGroup.replaceChildren();
    els.pointsSearch.value = "";
    els.pointsInversionFilter.checked = false;
    els.pointsHistoryList.replaceChildren();
    els.pointsHistoryCount.textContent = "0";
    els.pointsPageInfo.textContent = "—";
    els.pointsPrevPage.disabled = true;
    els.pointsNextPage.disabled = true;
    els.pointsSave.disabled = true;
    els.pointsBatchBar.classList.add("hidden");
    els.pointsNotice.classList.add("hidden");
    els.pointsNotice.textContent = "";
    els.pointsBackToDraft.classList.add("hidden");
    els.exportBtn.disabled = true;
    setPointsEmpty(
      true,
      "暂无商品积分",
      "请先在采集价格模块上传价格数据"
    );

    els.incentiveSummary.replaceChildren();
    els.incentiveHeadRow.replaceChildren();
    els.incentiveBody.replaceChildren();
    els.incentiveFilterGroup.replaceChildren();
    els.incentiveSearch.value = "";
    els.incentivePositiveFilter.checked = false;
    els.incentiveHistoryList.replaceChildren();
    els.incentiveHistoryCount.textContent = "0";
    els.incentivePageInfo.textContent = "—";
    els.incentivePrevPage.disabled = true;
    els.incentiveNextPage.disabled = true;
    els.incentiveSave.disabled = true;
    els.incentiveBatchBar.classList.add("hidden");
    els.incentiveNotice.classList.add("hidden");
    els.incentiveNotice.textContent = "";
    els.incentiveBackToCurrent.classList.add("hidden");
    els.incentiveRetry.classList.add("hidden");
    setIncentiveEmpty(
      true,
      "暂无激励期",
      "激励期只会在新的培育小版本保存后生成"
    );
  }

  function setIncentiveEmpty(show, title = "", text = "") {
    els.incentiveEmpty.classList.toggle("hidden", !show);
    const panel = els.incentiveTable.closest(".points-panel");
    if (panel) {
      panel.classList.toggle("is-empty", show);
    }
    if (show) {
      els.incentiveEmptyTitle.textContent = title;
      els.incentiveEmptyText.textContent = text;
    }
  }

  function setPointsEmpty(show, title = "", text = "") {
    els.pointsEmpty.classList.toggle("hidden", !show);
    const panel = els.pointsTable.closest(".points-panel");
    if (panel) {
      panel.classList.toggle("is-empty", show);
    }
    if (show) {
      els.pointsEmptyTitle.textContent = title;
      els.pointsEmptyText.textContent = text;
    }
  }

  async function loadPointsVersions(selectId = null) {
    const moduleKey = state.module;
    let versions;
    try {
      versions = await api("/api/product-points/versions");
    } catch (error) {
      toast(`无法读取商品积分版本：${error.message}`, "error", 6000);
      return;
    }
    if (moduleKey !== state.module) {
      return;
    }

    pointsState.versions = versions;
    renderPointsVersions();

    if (!versions.length) {
      clearPointsView();
      return;
    }

    let targetId = selectId;
    if (!targetId) {
      const stillExists = versions.some(
        (version) => version.id === pointsState.activeVersionId
      );
      targetId = stillExists
        ? pointsState.activeVersionId
        : versions[0].id;
    }
    await selectPointsVersion(targetId, { force: true });
  }

  function renderPointsVersions() {
    els.versionCount.textContent = String(pointsState.versions.length);
    els.versionList.replaceChildren();

    if (!pointsState.versions.length) {
      const empty = document.createElement("div");
      empty.className = "side-empty";
      empty.textContent = "暂无商品积分版本";
      els.versionList.append(empty);
      return;
    }

    for (const version of pointsState.versions) {
      const item = document.createElement("div");
      item.className = "version-item";
      if (version.id === pointsState.activeVersionId) {
        item.classList.add("active");
      }
      item.tabIndex = 0;
      item.setAttribute("role", "button");
      item.setAttribute(
        "aria-label",
        `查看 ${version.version_key} 商品积分版本`
      );

      const top = document.createElement("div");
      top.className = "version-top";

      const time = document.createElement("span");
      time.className = "version-time";
      time.textContent = version.version_key;

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-btn";
      deleteButton.title = "删除此商品积分版本";
      deleteButton.setAttribute("aria-label", "删除此商品积分版本");
      deleteButton.innerHTML = TRASH_ICON;
      deleteButton.addEventListener("click", (event) => {
        event.stopPropagation();
        askDeletePointsVersion(version);
      });

      top.append(time, deleteButton);

      const file = document.createElement("div");
      file.className = "version-file";
      file.textContent = version.price_version_deleted
        ? "来源价格版本已删除"
        : `价格版本 ${version.price_version_key || "—"}`;
      file.title = file.textContent;

      const chips = document.createElement("div");
      chips.className = "version-chips";
      chips.append(miniChip(`品规 ${version.item_count}`));
      if (version.inversion_count > 0) {
        chips.append(miniChip(`倒挂 ${version.inversion_count}`, true));
      }
      chips.append(miniChip(`小版本 ${version.small_version_count}`));

      item.append(top, file, chips);
      item.addEventListener("click", () => {
        if (
          guardPointsDirty(() =>
            selectPointsVersion(version.id, { force: true })
          )
        ) {
          return;
        }
        selectPointsVersion(version.id);
      });
      item.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          item.click();
        }
      });

      els.versionList.append(item);
    }
  }

  async function selectPointsVersion(versionId, options = {}) {
    if (!versionId) {
      return;
    }
    if (!options.force && guardPointsDirty(() => {
      selectPointsVersion(versionId, { force: true });
    })) {
      return;
    }

    pointsState.activeVersionId = versionId;
    state.activeVersionId = versionId;
    pointsState.page = 1;
    pointsState.selection.clear();
    incentiveState.page = 1;
    incentiveState.selection.clear();
    renderPointsVersions();

    if (pointsState.tab === "incentive") {
      await loadIncentiveVersionData(versionId);
      return;
    }
    await loadNurtureVersionData(versionId);
  }

  async function loadNurtureVersionData(versionId, baseDate = null) {
    if (!versionId) {
      return;
    }
    setLoading(true);
    try {
      const query = baseDate
        ? `?base_date=${encodeURIComponent(baseDate)}`
        : "";
      const detail = await api(
        `/api/product-points/versions/${versionId}${query}`
      );
      if (
        state.module !== "points" ||
        pointsState.activeVersionId !== versionId ||
        pointsState.tab !== "nurture"
      ) {
        return;
      }
      applyPointsDetail(detail);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyPointsDetail(detail) {
    pointsState.detail = detail;
    renderPointsCycleOptions(detail.version?.cycle_id || null);
    pointsState.entries = detail.entries || [];
    pointsState.mode = detail.mode;
    pointsState.currentSmallVersion = detail.current_small_version || null;
    pointsState.readOnly =
      !detail.is_latest ||
      detail.mode === "history" ||
      detail.mode === "empty";
    pointsState.dirty = false;
    pointsState.selection.clear();
    pointsState.page = 1;

    const versionIndex = pointsState.versions.findIndex(
      (version) => version.id === detail.version.id
    );
    if (versionIndex >= 0) {
      pointsState.versions[versionIndex] = {
        ...pointsState.versions[versionIndex],
        ...detail.version,
      };
    }
    renderPointsVersions();

    updatePointsHeader();
    renderPointsFilters();
    computePointsFiltered();
    renderPointsTable();
    renderPointsHistory();
    updatePointsSummary();
    updatePointsControls();
    renderPointsNotice();
  }

  function updatePointsHeader() {
    const detail = pointsState.detail;
    if (!detail) {
      return;
    }
    const version = detail.version;
    const priceText = version.price_version_deleted
      ? "来源价格版本已删除"
      : `价格版本 ${version.price_version_key}`;
    const readOnlyText = pointsState.readOnly ? " · 历史版本只读" : "";
    els.versionTitle.textContent =
      `培育商品积分 ${version.version_key}`;
    els.versionMeta.textContent =
      `${priceText} · ${version.source_filename || "—"} · ` +
      `生成于 ${version.created_at} · 品规 ${version.item_count} · ` +
      `倒挂 ${version.inversion_count}${readOnlyText}`;
    els.exportBtn.disabled = false;
  }

  function renderPointsNotice() {
    const detail = pointsState.detail;
    if (!detail) {
      els.pointsNotice.classList.add("hidden");
      return;
    }
    const messages = [];
    if (pointsState.readOnly) {
      messages.push(
        "当前为历史版本，只读；如需修改请点击“返回本期编辑”。"
      );
    }
    if (detail.version.price_version_deleted) {
      messages.push("来源价格版本已删除，商品积分快照仍保留。");
    }
    if (pointsState.mode === "today") {
      messages.push(
        "今天已有小版本，保存将覆盖当天版本并递增修订号。"
      );
    } else if (pointsState.mode === "saved") {
      messages.push(
        "当前周期已有小版本，保存将覆盖该周期版本并递增修订号。"
      );
    }
    if (!messages.length) {
      els.pointsNotice.classList.add("hidden");
      els.pointsNotice.textContent = "";
      return;
    }
    els.pointsNotice.textContent = messages.join(" ");
    els.pointsNotice.classList.remove("hidden");
  }

  function renderPointsFilters() {
    els.pointsFilterGroup.replaceChildren();
    const entries = pointsState.entries || [];
    const manufacturers = Array.from(
      new Set(entries.map((entry) => entry.manufacturer).filter(Boolean))
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));
    const classes = Array.from(
      new Set(entries.map((entry) => entry.price_class).filter(Boolean))
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));
    const subclasses = Array.from(
      new Set(
        entries.map((entry) => entry.price_subclass).filter(Boolean)
      )
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));

    els.pointsSearch.value = pointsState.filters.search;
    els.pointsInversionFilter.checked = pointsState.filters.inversion;

    const addSelect = (key, allLabel, options) => {
      const select = document.createElement("select");
      select.setAttribute("aria-label", allLabel);
      const all = document.createElement("option");
      all.value = "";
      all.textContent = allLabel;
      select.append(all);
      for (const option of options) {
        const element = document.createElement("option");
        element.value = option;
        element.textContent = option;
        select.append(element);
      }
      select.value = pointsState.filters[key] || "";
      if (select.value !== (pointsState.filters[key] || "")) {
        pointsState.filters[key] = "";
        select.value = "";
      }
      select.addEventListener("change", () => {
        pointsState.filters[key] = select.value;
        pointsFiltersChanged();
      });
      els.pointsFilterGroup.append(select);
    };

    addSelect("manufacturer", "全部生产厂商", manufacturers);
    addSelect("price_class", "全部价类", classes);
    addSelect("price_subclass", "全部价类细分", subclasses);
  }

  function pointsFiltersChanged() {
    pointsState.selection.clear();
    pointsState.page = 1;
    computePointsFiltered();
    renderPointsTable();
    updatePointsSummary();
    updatePointsControls();
  }

  function computePointsFiltered() {
    const filters = pointsState.filters;
    const keyword = String(filters.search || "").trim().toLowerCase();
    pointsState.filtered = (pointsState.entries || []).filter((entry) => {
      if (keyword) {
        const text = [
          entry.name,
          entry.barcode,
          entry.manufacturer,
        ]
          .join(" ")
          .toLowerCase();
        if (!text.includes(keyword)) {
          return false;
        }
      }
      if (
        filters.manufacturer &&
        entry.manufacturer !== filters.manufacturer
      ) {
        return false;
      }
      if (
        filters.price_class &&
        entry.price_class !== filters.price_class
      ) {
        return false;
      }
      if (
        filters.price_subclass &&
        entry.price_subclass !== filters.price_subclass
      ) {
        return false;
      }
      if (
        filters.inversion &&
        !(entry.spread !== null && entry.spread < 0)
      ) {
        return false;
      }
      return true;
    });
  }

  function renderPointsTable() {
    els.pointsHeadRow.replaceChildren();

    const headCheck = document.createElement("th");
    headCheck.className = "points-check";
    const headCheckbox = document.createElement("input");
    headCheckbox.type = "checkbox";
    headCheckbox.disabled = pointsState.readOnly;
    const allSelected =
      pointsState.filtered.length > 0 &&
      pointsState.filtered.every((entry) =>
        pointsState.selection.has(entry.item_id)
      );
    const someSelected = pointsState.filtered.some((entry) =>
      pointsState.selection.has(entry.item_id)
    );
    headCheckbox.checked = allSelected;
    headCheckbox.indeterminate = !allSelected && someSelected;
    headCheckbox.addEventListener("change", () => {
      if (headCheckbox.checked) {
        for (const entry of pointsState.filtered) {
          pointsState.selection.add(entry.item_id);
        }
      } else {
        for (const entry of pointsState.filtered) {
          pointsState.selection.delete(entry.item_id);
        }
      }
      renderPointsTable();
      updatePointsControls();
    });
    headCheck.append(headCheckbox);
    els.pointsHeadRow.append(headCheck);

    const columns = [
      ["序号", "points-num"],
      ["商品名称", ""],
      ["生产厂商", ""],
      ["价类", ""],
      ["价类细分", ""],
      ["批发价", "points-num"],
      ["亏损积分", "points-num"],
      ["基础积分", "points-num"],
      ["测算积分", "points-num"],
      ["上期积分", "points-num"],
      ["本期积分", "points-num"],
      ["是否启用", "points-flag"],
      ["是否人工赋分", "points-flag"],
    ];
    for (const [label, className] of columns) {
      const th = document.createElement("th");
      th.textContent = label;
      if (className) {
        th.className = className;
      }
      els.pointsHeadRow.append(th);
    }

    els.pointsBody.replaceChildren();
    const total = pointsState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / pointsState.pageSize)
    );
    if (pointsState.page > totalPages) {
      pointsState.page = totalPages;
    }
    const start = (pointsState.page - 1) * pointsState.pageSize;
    const items = pointsState.filtered.slice(
      start,
      start + pointsState.pageSize
    );

    if (!items.length) {
      setPointsEmpty(
        true,
        pointsState.entries.length
          ? "没有匹配的商品"
          : "该版本暂无品规",
        pointsState.entries.length
          ? "请调整搜索关键词或筛选条件后重试"
          : "请确认价格版本中是否有有效数据"
      );
      renderPointsPagination();
      return;
    }

    setPointsEmpty(false);
    const fragment = document.createDocumentFragment();
    for (const entry of items) {
      fragment.append(renderPointsRow(entry));
    }
    els.pointsBody.append(fragment);
    renderPointsPagination();
  }

  function renderPointsRow(entry) {
    const tr = document.createElement("tr");
    tr.classList.toggle("is-disabled", !entry.is_enabled);

    const checkCell = document.createElement("td");
    checkCell.className = "points-check";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = pointsState.selection.has(entry.item_id);
    checkbox.disabled = pointsState.readOnly;
    checkbox.setAttribute(
      "aria-label",
      `选择 ${entry.name || "商品"}`
    );
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        pointsState.selection.add(entry.item_id);
      } else {
        pointsState.selection.delete(entry.item_id);
      }
      renderPointsTable();
      updatePointsControls();
    });
    checkCell.append(checkbox);
    tr.append(checkCell);

    const addTextCell = (value, className = "") => {
      const td = document.createElement("td");
      if (className) {
        td.className = className;
      }
      td.textContent = value;
      tr.append(td);
      return td;
    };

    addTextCell(String(entry.seq), "points-num");
    addTextCell(entry.name || "—", "points-name");
    addTextCell(entry.manufacturer || "—");
    const classCell = document.createElement("td");
    const classChip = document.createElement("span");
    classChip.className = "class-chip";
    classChip.textContent = entry.price_class || "—";
    classCell.append(classChip);
    tr.append(classCell);
    addTextCell(entry.price_subclass || "—");

    const priceCell = document.createElement("td");
    priceCell.className = "points-num";
    const priceText = document.createElement("span");
    priceText.textContent = formatPrice(entry.wholesale_price);
    if (entry.price_missing) {
      priceText.className = "points-price-missing";
      priceText.title = "批发价或流通价缺失，亏损/基础积分按 0 处理";
    }
    priceCell.append(priceText);
    tr.append(priceCell);

    addTextCell(formatPoints(entry.loss_points), "points-num");
    addTextCell(formatPoints(entry.base_points), "points-num");
    addTextCell(formatPoints(entry.estimated_points), "points-num");
    addTextCell(formatPoints(entry.previous_points), "points-num");

    const currentCell = document.createElement("td");
    currentCell.className = "points-num";
    if (pointsState.readOnly) {
      const span = document.createElement("span");
      span.className = "points-readonly-value";
      span.textContent = formatPoints(entry.current_points);
      currentCell.append(span);
    } else {
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.value = String(entry.current_points ?? 0);
      input.dataset.itemId = String(entry.item_id);
      input.setAttribute(
        "aria-label",
        `${entry.name || "商品"}本期积分`
      );
      input.addEventListener("input", () => {
        const raw = input.value.trim();
        if (raw === "") {
          markPointsInvalid(input, true);
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(input, true);
          return;
        }
        markPointsInvalid(input, false);
        entry.current_points = value;
        pointsState.dirty = true;
        updatePointsSummary();
        updatePointsControls();
      });
      input.addEventListener("blur", () => {
        if (input.value.trim() === "") {
          input.value = "0";
          entry.current_points = 0;
          markPointsInvalid(input, false);
          pointsState.dirty = true;
          updatePointsSummary();
          updatePointsControls();
        }
      });
      currentCell.append(input);
    }
    tr.append(currentCell);

    const enabledCell = document.createElement("td");
    enabledCell.className = "points-flag";
    const enabled = document.createElement("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(entry.is_enabled);
    enabled.disabled = pointsState.readOnly;
    enabled.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否启用`
    );
    enabled.addEventListener("change", () => {
      entry.is_enabled = enabled.checked;
      tr.classList.toggle("is-disabled", !entry.is_enabled);
      pointsState.dirty = true;
      updatePointsSummary();
      updatePointsControls();
    });
    enabledCell.append(enabled);
    tr.append(enabledCell);

    const manualCell = document.createElement("td");
    manualCell.className = "points-flag";
    const manual = document.createElement("input");
    manual.type = "checkbox";
    manual.checked = Boolean(entry.is_manual);
    manual.disabled = pointsState.readOnly;
    manual.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否人工赋分`
    );
    manual.addEventListener("change", () => {
      entry.is_manual = manual.checked;
      entry.estimated_points = entry.is_manual
        ? entry.loss_based_points
        : entry.class_points;
      entry.current_points = entry.estimated_points;
      pointsState.dirty = true;
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });
    manualCell.append(manual);
    tr.append(manualCell);

    return tr;
  }

  function markPointsInvalid(input, invalid) {
    const cell = input.closest("td");
    if (cell) {
      cell.classList.toggle("is-invalid", invalid);
    }
  }

  function syncPointsInputs() {
    const byId = new Map(
      pointsState.entries.map((entry) => [
        String(entry.item_id),
        entry,
      ])
    );
    const inputs = els.pointsBody.querySelectorAll(
      "input[data-item-id]"
    );
    for (const input of inputs) {
      const entry = byId.get(input.dataset.itemId);
      if (!entry) {
        continue;
      }
      const raw = input.value.trim();
      if (raw === "") {
        input.value = "0";
        entry.current_points = 0;
        markPointsInvalid(input, false);
        continue;
      }
      const value = Number(raw);
      if (!Number.isInteger(value) || value < 0) {
        markPointsInvalid(input, true);
        return false;
      }
      markPointsInvalid(input, false);
      entry.current_points = value;
    }
    return true;
  }

  function renderPointsPagination() {
    const total = pointsState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / pointsState.pageSize)
    );
    els.pointsPageInfo.textContent = total
      ? `共 ${total} 条 · 第 ${pointsState.page} / ${totalPages} 页`
      : "共 0 条";
    els.pointsPrevPage.disabled =
      pointsState.page <= 1 || total === 0;
    els.pointsNextPage.disabled =
      total === 0 || pointsState.page >= totalPages;
  }

  function updatePointsSummary() {
    const entries = pointsState.entries || [];
    const enabled = entries.filter((entry) => entry.is_enabled);
    const cards = [
      {
        label: "品规总数",
        value: entries.length,
        tone: "",
        hint: "当前大版本全部品规",
      },
      {
        label: "倒挂品规",
        value: entries.filter(
          (entry) => entry.spread !== null && entry.spread < 0
        ).length,
        tone: "red",
        hint: "流通价差为负",
      },
      {
        label: "启用商品",
        value: enabled.length,
        tone: "blue",
        hint: "计入积分合计",
      },
      {
        label: "启用测算积分",
        value: formatPoints(
          enabled.reduce(
            (sum, entry) =>
              sum + Number(entry.estimated_points || 0),
            0
          )
        ),
        tone: "blue",
        hint: "仅统计已启用商品",
      },
      {
        label: "启用本期积分",
        value: formatPoints(
          enabled.reduce(
            (sum, entry) => sum + Number(entry.current_points || 0),
            0
          )
        ),
        tone: "green",
        hint: "仅统计已启用商品",
      },
      {
        label: "小版本数",
        value: (pointsState.detail?.small_versions || []).length,
        tone: "gray",
        hint: "当天重复保存只算一个",
      },
    ];

    els.pointsSummary.replaceChildren(
      ...cards.map((card) => {
        const element = document.createElement("div");
        element.className = `summary-card ${card.tone || ""}`.trim();
        const label = document.createElement("span");
        label.className = "summary-label";
        label.textContent = card.label;
        const value = document.createElement("strong");
        value.className = "summary-value";
        value.textContent = String(card.value);
        const hint = document.createElement("span");
        hint.className = "summary-hint";
        hint.textContent = card.hint;
        element.append(label, value, hint);
        return element;
      })
    );
  }

  function updatePointsControls() {
    const readOnly = pointsState.readOnly;
    const canSave =
      !readOnly &&
      !pointsState.saving &&
      (pointsState.mode === "draft" || pointsState.dirty);
    els.pointsSave.disabled = !canSave;
    els.pointsSave.textContent =
      pointsState.mode === "today"
        ? "保存并覆盖今日版本"
        : "保存本期积分";
    els.pointsSave.classList.toggle("hidden", readOnly);
    els.pointsBatchBar.classList.toggle(
      "hidden",
      readOnly || pointsState.selection.size === 0
    );
    els.pointsSelectionInfo.textContent =
      `已选 ${pointsState.selection.size} 项`;
    els.pointsBatchEnable.disabled = readOnly;
    els.pointsBatchDisable.disabled = readOnly;
    els.pointsBatchManual.disabled = readOnly;
    els.pointsBatchClass.disabled = readOnly;
    els.pointsBackToDraft.classList.toggle(
      "hidden",
      !(readOnly && pointsState.detail?.is_latest)
    );
    els.exportBtn.disabled =
      pointsState.tab === "incentive"
        ? !incentiveState.period
        : !pointsState.detail;
  }

  function renderPointsHistory() {
    const list = pointsState.detail?.small_versions || [];
    els.pointsHistoryCount.textContent = String(list.length);
    els.pointsHistoryList.replaceChildren();

    if (!list.length) {
      const empty = document.createElement("div");
      empty.className = "points-history-empty";
      empty.textContent = "暂无已保存的小版本，保存后显示。";
      els.pointsHistoryList.append(empty);
      return;
    }

    for (const small of list) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "points-history-item";
      const activeId = pointsState.currentSmallVersion?.id;
      if (
        activeId === small.id &&
        (pointsState.mode === "today" ||
          pointsState.mode === "history")
      ) {
        button.classList.add("active");
      }

      const date = document.createElement("span");
      date.className = "points-history-date";
      date.textContent =
        `${small.version_date} · 第 ${small.revision} 次保存`;
      const meta = document.createElement("span");
      meta.className = "points-history-meta";
      meta.textContent =
        `启用 ${small.enabled_count} 个 · ` +
        `测算 ${formatPoints(small.enabled_estimated_total)} · ` +
        `本期 ${formatPoints(small.enabled_current_total)}`;
      button.append(date, meta);
      button.addEventListener("click", () => {
        if (
          guardPointsDirty(() =>
            viewPointsSmallVersion(small.id)
          )
        ) {
          return;
        }
        viewPointsSmallVersion(small.id);
      });
      els.pointsHistoryList.append(button);
    }
  }

  async function viewPointsSmallVersion(smallVersionId) {
    if (!pointsState.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/small-versions/${smallVersionId}`
      );
      if (state.module !== "points") {
        return;
      }
      pointsState.entries = data.entries || [];
      pointsState.filtered = [];
      pointsState.selection.clear();
      pointsState.dirty = false;
      pointsState.readOnly = true;
      pointsState.mode = "history";
      pointsState.currentSmallVersion = data.small_version;
      pointsState.page = 1;
      els.versionTitle.textContent =
        `培育商品积分 ${data.version.version_key}`;
      els.versionMeta.textContent =
        `历史小版本 ${data.small_version.version_date} · ` +
        `第 ${data.small_version.revision} 次保存 · 只读`;
      els.exportBtn.disabled = false;
      renderPointsFilters();
      computePointsFiltered();
      renderPointsTable();
      renderPointsHistory();
      updatePointsSummary();
      updatePointsControls();
      renderPointsNotice();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyPointsBatch(mutator, message) {
    if (pointsState.readOnly || !pointsState.selection.size) {
      return;
    }
    for (const entry of pointsState.entries) {
      if (pointsState.selection.has(entry.item_id)) {
        mutator(entry);
      }
    }
    pointsState.dirty = true;
    renderPointsTable();
    updatePointsSummary();
    updatePointsControls();
    toast(message, "success", 2600);
  }

  function askSavePoints() {
    if (pointsState.readOnly || pointsState.saving) {
      return;
    }
    if (!syncPointsInputs()) {
      toast("本期积分必须为非负整数，请检查标注单元格", "error", 5000);
      return;
    }
    const invalid = pointsState.entries.some(
      (entry) =>
        !Number.isInteger(entry.current_points) ||
        entry.current_points < 0
    );
    if (invalid) {
      toast("存在无效的本期积分，请检查后再保存", "error", 5000);
      return;
    }
    const enabled = pointsState.entries.filter(
      (entry) => entry.is_enabled
    );
    const detail = pointsState.detail;
    const targetWeek = pointsState.weekCycles.find(
      (week) => week.id === pointsState.cycleId
    );
    const targetLabel = targetWeek
      ? `${targetWeek.label}（${targetWeek.period_end}）`
      : `${todayValue()}（今天）`;
    const existsTarget = Boolean(
      targetWeek &&
        (detail.small_versions || []).some(
          (small) => small.version_date === targetWeek.period_end
        )
    );
    const text =
      `大版本：${detail.version.version_key}；` +
      `小版本：${targetLabel}` +
      (existsTarget ? "，将覆盖该周期已有版本" : "") +
      `；品规：${pointsState.entries.length} 个；` +
      `启用：${enabled.length} 个；` +
      `启用本期积分合计：${formatPoints(
        enabled.reduce(
          (sum, entry) => sum + entry.current_points,
          0
        )
      )}。保存后历史版本保持只读。`;
    openConfirm({
      title: "保存培育商品积分",
      text,
      confirmLabel: "确认保存",
      danger: false,
      action: savePoints,
    });
  }

  async function savePoints() {
    const detail = pointsState.detail;
    if (!detail || pointsState.saving) {
      return;
    }
    if (!pointsState.cycleId) {
      toast("请先选择保存到的周度小版本", "error", 4200);
      return;
    }
    const targetWeek = pointsState.weekCycles.find(
      (week) => week.id === pointsState.cycleId
    );
    const targetDate = targetWeek?.period_end || null;
    const sameSmallVersion =
      targetDate &&
      pointsState.currentSmallVersion?.version_date === targetDate;
    const existingSmall = (detail.small_versions || []).find(
      (small) => small.version_date === targetDate
    );
    if (
      existingSmall &&
      pointsState.currentSmallVersion?.id !== existingSmall.id
    ) {
      toast(
        "该周已有小版本，请先在下方小版本列表打开后再修改，避免覆盖已有数据",
        "error",
        6000
      );
      return;
    }
    pointsState.saving = true;
    updatePointsControls();
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${pointsState.activeVersionId}/save`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            entries: pointsState.entries.map((entry) => ({
              item_id: entry.item_id,
              is_enabled: Boolean(entry.is_enabled),
              is_manual: Boolean(entry.is_manual),
              current_points: Number(entry.current_points || 0),
            })),
            cycle_id: pointsState.cycleId,
            base_date: sameSmallVersion
              ? pointsState.currentSmallVersion.version_date
              : null,
            base_revision: sameSmallVersion
              ? pointsState.currentSmallVersion.revision
              : null,
          }),
        }
      );
      if (state.module !== "points") {
        return;
      }
      applyPointsDetail(data);
      const small = data.current_small_version;
      toast(
        small
          ? `已保存 ${small.version_date} 小版本（第 ${small.revision} 次保存）`
          : "商品积分已保存",
        "success",
        4200
      );
      if (data.incentive_error) {
        toast(
          `培育积分已保存，但激励期生成失败：${data.incentive_error}`,
          "error",
          8000
        );
      }
    } catch (error) {
      toast(error.message, "error", 6000);
      if (error.message.includes("刷新")) {
        await selectPointsVersion(pointsState.activeVersionId, {
          force: true,
        });
      }
    } finally {
      pointsState.saving = false;
      setLoading(false);
      updatePointsControls();
    }
  }

  function askDeletePointsVersion(version) {
    openConfirm({
      title: "删除商品积分大版本",
      text:
        `将删除 ${version.version_key} 商品积分大版本，` +
        `包含 ${version.item_count} 个品规、` +
        `${version.small_version_count} 个小版本及全部手工积分。` +
        "对应的激励商品积分版本也会一并删除，删除后无法恢复。",
      confirmLabel: "确认删除",
      danger: true,
      action: () => deletePointsVersion(version),
    });
  }

  async function deletePointsVersion(version) {
    setLoading(true);
    try {
      await api(`/api/product-points/versions/${version.id}`, {
        method: "DELETE",
      });
      toast("商品积分大版本已删除", "success");
      if (pointsState.activeVersionId === version.id) {
        pointsState.activeVersionId = null;
      }
      await loadPointsVersions();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function pointsExportUrl() {
    if (!pointsState.activeVersionId) {
      return "";
    }
    let url = `/api/product-points/versions/${pointsState.activeVersionId}/export`;
    if (
      pointsState.mode === "history" &&
      pointsState.currentSmallVersion
    ) {
      url += `?small_version_id=${pointsState.currentSmallVersion.id}`;
    }
    return url;
  }

  // ---------- incentive points ----------

  let incentiveSearchTimer = null;

  async function loadIncentiveVersionData(versionId) {
    if (!versionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${versionId}/incentive`
      );
      if (
        state.module !== "points" ||
        pointsState.activeVersionId !== versionId ||
        pointsState.tab !== "incentive"
      ) {
        return;
      }
      applyIncentiveDetail(data);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyIncentiveDetail(data) {
    incentiveState.detail = data;
    incentiveState.periods = data.periods || [];
    incentiveState.period = data.current_period || null;
    incentiveState.entries = data.entries || [];
    incentiveState.readOnly = !data.editable;
    incentiveState.dirty = false;
    incentiveState.selection.clear();
    incentiveState.page = 1;

    updateIncentiveHeader();

    if (!incentiveState.period) {
      incentiveState.filtered = [];
      incentiveState.filters = {
        search: "",
        manufacturer: "",
        price_class: "",
        price_subclass: "",
        positiveOnly: false,
      };
      els.incentiveSummary.replaceChildren();
      els.incentiveHeadRow.replaceChildren();
      els.incentiveBody.replaceChildren();
      els.incentiveFilterGroup.replaceChildren();
      els.incentiveSearch.value = "";
      els.incentivePositiveFilter.checked = false;
      setIncentiveEmpty(
        true,
        "暂无激励期",
        data.message ||
          "激励期只会在新的培育小版本保存后生成"
      );
      renderIncentiveHistory();
      updateIncentiveControls();
      renderIncentiveNotice();
      return;
    }

    renderIncentiveFilters();
    computeIncentiveFiltered();
    renderIncentiveTable();
    renderIncentiveHistory();
    updateIncentiveSummary();
    updateIncentiveControls();
    renderIncentiveNotice();
  }

  function updateIncentiveHeader() {
    const data = incentiveState.detail;
    if (!data) {
      return;
    }
    const nurture = data.nurture_version;
    const period = incentiveState.period;
    const periodText = period
      ? `对应培育期 ${period.version_date} · 第 ${period.revision} 次保存`
      : data.message || "暂无激励期";
    const readOnlyText = incentiveState.readOnly ? " · 历史只读" : "";
    els.versionTitle.textContent =
      `激励商品积分 ${nurture.version_key}`;
    els.versionMeta.textContent =
      `价格版本 ${nurture.price_version_key} · ` +
      `${nurture.source_filename || "—"} · ${periodText}${readOnlyText}`;
    els.exportBtn.disabled = !period;
  }

  function renderIncentiveNotice() {
    const data = incentiveState.detail;
    if (!data) {
      els.incentiveNotice.classList.add("hidden");
      return;
    }
    const messages = [];
    if (data.message) {
      messages.push(data.message);
    }
    if (incentiveState.readOnly && incentiveState.period) {
      messages.push("当前为历史激励期，只读。");
    }
    if (data.can_retry) {
      messages.push("最新培育期尚未生成激励期，可点击“重试生成本期”。");
    }
    if (!messages.length) {
      els.incentiveNotice.classList.add("hidden");
      els.incentiveNotice.textContent = "";
      return;
    }
    els.incentiveNotice.textContent = messages.join(" ");
    els.incentiveNotice.classList.remove("hidden");
  }

  function renderIncentiveFilters() {
    els.incentiveFilterGroup.replaceChildren();
    const entries = incentiveState.entries || [];
    const manufacturers = Array.from(
      new Set(entries.map((entry) => entry.manufacturer).filter(Boolean))
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));
    const classes = Array.from(
      new Set(entries.map((entry) => entry.price_class).filter(Boolean))
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));
    const subclasses = Array.from(
      new Set(
        entries.map((entry) => entry.price_subclass).filter(Boolean)
      )
    ).sort((left, right) => left.localeCompare(right, "zh-CN"));

    els.incentiveSearch.value = incentiveState.filters.search;
    els.incentivePositiveFilter.checked =
      incentiveState.filters.positiveOnly;

    const addSelect = (key, allLabel, options) => {
      const select = document.createElement("select");
      select.setAttribute("aria-label", allLabel);
      const all = document.createElement("option");
      all.value = "";
      all.textContent = allLabel;
      select.append(all);
      for (const option of options) {
        const element = document.createElement("option");
        element.value = option;
        element.textContent = option;
        select.append(element);
      }
      select.value = incentiveState.filters[key] || "";
      if (select.value !== (incentiveState.filters[key] || "")) {
        incentiveState.filters[key] = "";
        select.value = "";
      }
      select.addEventListener("change", () => {
        incentiveState.filters[key] = select.value;
        incentiveFiltersChanged();
      });
      els.incentiveFilterGroup.append(select);
    };

    addSelect("manufacturer", "全部生产厂商", manufacturers);
    addSelect("price_class", "全部价类", classes);
    addSelect("price_subclass", "全部价类细分", subclasses);
  }

  function incentiveFiltersChanged() {
    incentiveState.selection.clear();
    incentiveState.page = 1;
    computeIncentiveFiltered();
    renderIncentiveTable();
    updateIncentiveSummary();
    updateIncentiveControls();
  }

  function computeIncentiveFiltered() {
    const filters = incentiveState.filters;
    const keyword = String(filters.search || "").trim().toLowerCase();
    incentiveState.filtered = (incentiveState.entries || []).filter(
      (entry) => {
        if (keyword) {
          const text = [
            entry.name,
            entry.barcode,
            entry.manufacturer,
          ]
            .join(" ")
            .toLowerCase();
          if (!text.includes(keyword)) {
            return false;
          }
        }
        if (
          filters.manufacturer &&
          entry.manufacturer !== filters.manufacturer
        ) {
          return false;
        }
        if (
          filters.price_class &&
          entry.price_class !== filters.price_class
        ) {
          return false;
        }
        if (
          filters.price_subclass &&
          entry.price_subclass !== filters.price_subclass
        ) {
          return false;
        }
        if (
          filters.positiveOnly &&
          Number(entry.spread_points || 0) <= 0
        ) {
          return false;
        }
        return true;
      }
    );
  }

  function renderIncentiveTable() {
    els.incentiveHeadRow.replaceChildren();

    const headCheck = document.createElement("th");
    headCheck.className = "points-check";
    const headCheckbox = document.createElement("input");
    headCheckbox.type = "checkbox";
    headCheckbox.disabled = incentiveState.readOnly;
    const allSelected =
      incentiveState.filtered.length > 0 &&
      incentiveState.filtered.every((entry) =>
        incentiveState.selection.has(entry.item_id)
      );
    const someSelected = incentiveState.filtered.some((entry) =>
      incentiveState.selection.has(entry.item_id)
    );
    headCheckbox.checked = allSelected;
    headCheckbox.indeterminate = !allSelected && someSelected;
    headCheckbox.addEventListener("change", () => {
      if (headCheckbox.checked) {
        for (const entry of incentiveState.filtered) {
          incentiveState.selection.add(entry.item_id);
        }
      } else {
        for (const entry of incentiveState.filtered) {
          incentiveState.selection.delete(entry.item_id);
        }
      }
      renderIncentiveTable();
      updateIncentiveControls();
    });
    headCheck.append(headCheckbox);
    els.incentiveHeadRow.append(headCheck);

    const columns = [
      ["序号", "points-num"],
      ["商品名称", ""],
      ["生产厂商", ""],
      ["价类", ""],
      ["价类细分", ""],
      ["批发价", "points-num"],
      ["顺价积分", "points-num"],
      ["测算积分", "points-num"],
      ["上期积分", "points-num"],
      ["本期积分", "points-num"],
      ["是否启用", "points-flag"],
      ["是否人工赋分", "points-flag"],
    ];
    for (const [label, className] of columns) {
      const th = document.createElement("th");
      th.textContent = label;
      if (className) {
        th.className = className;
      }
      els.incentiveHeadRow.append(th);
    }

    els.incentiveBody.replaceChildren();
    const total = incentiveState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / incentiveState.pageSize)
    );
    if (incentiveState.page > totalPages) {
      incentiveState.page = totalPages;
    }
    const start = (incentiveState.page - 1) * incentiveState.pageSize;
    const items = incentiveState.filtered.slice(
      start,
      start + incentiveState.pageSize
    );

    if (!items.length) {
      setIncentiveEmpty(
        true,
        incentiveState.entries.length
          ? "没有匹配的商品"
          : "暂无可激励商品",
        incentiveState.entries.length
          ? "请调整搜索关键词或筛选条件后重试"
          : "当前价格版本没有溢价商品"
      );
      renderIncentivePagination();
      return;
    }

    setIncentiveEmpty(false);
    const fragment = document.createDocumentFragment();
    for (const entry of items) {
      fragment.append(renderIncentiveRow(entry));
    }
    els.incentiveBody.append(fragment);
    renderIncentivePagination();
  }

  function renderIncentiveRow(entry) {
    const tr = document.createElement("tr");
    tr.classList.toggle("is-disabled", !entry.is_enabled);

    const checkCell = document.createElement("td");
    checkCell.className = "points-check";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = incentiveState.selection.has(entry.item_id);
    checkbox.disabled = incentiveState.readOnly;
    checkbox.setAttribute(
      "aria-label",
      `选择 ${entry.name || "商品"}`
    );
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        incentiveState.selection.add(entry.item_id);
      } else {
        incentiveState.selection.delete(entry.item_id);
      }
      renderIncentiveTable();
      updateIncentiveControls();
    });
    checkCell.append(checkbox);
    tr.append(checkCell);

    const addTextCell = (value, className = "") => {
      const td = document.createElement("td");
      if (className) {
        td.className = className;
      }
      td.textContent = value;
      tr.append(td);
      return td;
    };

    addTextCell(String(entry.seq), "points-num");
    addTextCell(entry.name || "—", "points-name");
    addTextCell(entry.manufacturer || "—");
    const classCell = document.createElement("td");
    const classChip = document.createElement("span");
    classChip.className = "class-chip";
    classChip.textContent = entry.price_class || "—";
    classCell.append(classChip);
    tr.append(classCell);
    addTextCell(entry.price_subclass || "—");

    const priceCell = document.createElement("td");
    priceCell.className = "points-num";
    const priceText = document.createElement("span");
    priceText.textContent = formatPrice(entry.wholesale_price);
    if (entry.price_review_status === "待审核") {
      priceText.className = "points-price-missing";
      priceText.title = "该价格记录在价格模块中为待审核";
    }
    priceCell.append(priceText);
    tr.append(priceCell);

    addTextCell(formatPoints(entry.spread_points), "points-num");
    addTextCell(formatPoints(entry.estimated_points), "points-num");
    addTextCell(formatPoints(entry.previous_points), "points-num");

    const currentCell = document.createElement("td");
    currentCell.className = "points-num";
    if (incentiveState.readOnly || !entry.is_manual) {
      const span = document.createElement("span");
      span.className = entry.is_manual
        ? "points-readonly-value"
        : "points-locked-value";
      span.textContent = formatPoints(entry.current_points);
      if (!entry.is_manual && !incentiveState.readOnly) {
        span.title = "未开启人工赋分，本期自动取测算积分";
      }
      currentCell.append(span);
    } else {
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.step = "1";
      input.value = String(entry.current_points ?? 0);
      input.dataset.itemId = String(entry.item_id);
      input.setAttribute(
        "aria-label",
        `${entry.name || "商品"}本期积分`
      );
      input.addEventListener("input", () => {
        const raw = input.value.trim();
        if (raw === "") {
          markPointsInvalid(input, true);
          return;
        }
        const value = Number(raw);
        if (!Number.isInteger(value) || value < 0) {
          markPointsInvalid(input, true);
          return;
        }
        markPointsInvalid(input, false);
        entry.current_points = value;
        incentiveState.dirty = true;
        updateIncentiveSummary();
        updateIncentiveControls();
      });
      input.addEventListener("blur", () => {
        if (input.value.trim() === "") {
          input.value = "0";
          entry.current_points = 0;
          markPointsInvalid(input, false);
          incentiveState.dirty = true;
          updateIncentiveSummary();
          updateIncentiveControls();
        }
      });
      currentCell.append(input);
    }
    tr.append(currentCell);

    const enabledCell = document.createElement("td");
    enabledCell.className = "points-flag";
    const enabled = document.createElement("input");
    enabled.type = "checkbox";
    enabled.checked = Boolean(entry.is_enabled);
    enabled.disabled = incentiveState.readOnly;
    enabled.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否启用`
    );
    enabled.addEventListener("change", () => {
      entry.is_enabled = enabled.checked;
      tr.classList.toggle("is-disabled", !entry.is_enabled);
      incentiveState.dirty = true;
      updateIncentiveSummary();
      updateIncentiveControls();
    });
    enabledCell.append(enabled);
    tr.append(enabledCell);

    const manualCell = document.createElement("td");
    manualCell.className = "points-flag";
    const manual = document.createElement("input");
    manual.type = "checkbox";
    manual.checked = Boolean(entry.is_manual);
    manual.disabled = incentiveState.readOnly;
    manual.setAttribute(
      "aria-label",
      `${entry.name || "商品"}是否人工赋分`
    );
    manual.addEventListener("change", () => {
      entry.is_manual = manual.checked;
      entry.current_points = entry.estimated_points;
      incentiveState.dirty = true;
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });
    manualCell.append(manual);
    tr.append(manualCell);

    return tr;
  }

  function syncIncentiveInputs() {
    const byId = new Map(
      incentiveState.entries.map((entry) => [
        String(entry.item_id),
        entry,
      ])
    );
    const inputs = els.incentiveBody.querySelectorAll(
      "input[data-item-id]"
    );
    for (const input of inputs) {
      const entry = byId.get(input.dataset.itemId);
      if (!entry) {
        continue;
      }
      const raw = input.value.trim();
      if (raw === "") {
        input.value = "0";
        entry.current_points = 0;
        markPointsInvalid(input, false);
        continue;
      }
      const value = Number(raw);
      if (!Number.isInteger(value) || value < 0) {
        markPointsInvalid(input, true);
        return false;
      }
      markPointsInvalid(input, false);
      entry.current_points = value;
    }
    return true;
  }

  function renderIncentivePagination() {
    const total = incentiveState.filtered.length;
    const totalPages = Math.max(
      1,
      Math.ceil(total / incentiveState.pageSize)
    );
    els.incentivePageInfo.textContent = total
      ? `共 ${total} 条 · 第 ${incentiveState.page} / ${totalPages} 页`
      : "共 0 条";
    els.incentivePrevPage.disabled =
      incentiveState.page <= 1 || total === 0;
    els.incentiveNextPage.disabled =
      total === 0 || incentiveState.page >= totalPages;
  }

  function updateIncentiveSummary() {
    const entries = incentiveState.entries || [];
    const enabled = entries.filter((entry) => entry.is_enabled);
    const cards = [
      {
        label: "溢价品规",
        value: entries.length,
        tone: "",
        hint: "当前价格版本全部溢价商品",
      },
      {
        label: "启用商品",
        value: enabled.length,
        tone: "blue",
        hint: "计入积分合计",
      },
      {
        label: "启用顺价积分",
        value: formatPoints(
          enabled.reduce(
            (sum, entry) => sum + Number(entry.spread_points || 0),
            0
          )
        ),
        tone: "blue",
        hint: "仅统计已启用商品",
      },
      {
        label: "启用测算积分",
        value: formatPoints(
          enabled.reduce(
            (sum, entry) =>
              sum + Number(entry.estimated_points || 0),
            0
          )
        ),
        tone: "blue",
        hint: "仅统计已启用商品",
      },
      {
        label: "启用本期积分",
        value: formatPoints(
          enabled.reduce(
            (sum, entry) => sum + Number(entry.current_points || 0),
            0
          )
        ),
        tone: "green",
        hint: "仅统计已启用商品",
      },
      {
        label: "激励期数",
        value: (incentiveState.detail?.periods || []).length,
        tone: "gray",
        hint: "对应培育小版本",
      },
    ];

    els.incentiveSummary.replaceChildren(
      ...cards.map((card) => {
        const element = document.createElement("div");
        element.className = `summary-card ${card.tone || ""}`.trim();
        const label = document.createElement("span");
        label.className = "summary-label";
        label.textContent = card.label;
        const value = document.createElement("strong");
        value.className = "summary-value";
        value.textContent = String(card.value);
        const hint = document.createElement("span");
        hint.className = "summary-hint";
        hint.textContent = card.hint;
        element.append(label, value, hint);
        return element;
      })
    );
  }

  function updateIncentiveControls() {
    const readOnly = incentiveState.readOnly;
    const canSave =
      Boolean(incentiveState.period) &&
      !readOnly &&
      !incentiveState.saving &&
      incentiveState.dirty;
    els.incentiveSave.disabled = !canSave;
    els.incentiveSave.classList.toggle("hidden", readOnly);
    els.incentiveBatchBar.classList.toggle(
      "hidden",
      readOnly || incentiveState.selection.size === 0
    );
    els.incentiveSelectionInfo.textContent =
      `已选 ${incentiveState.selection.size} 项`;
    els.incentiveBatchEnable.disabled = readOnly;
    els.incentiveBatchDisable.disabled = readOnly;
    els.incentiveBatchManual.disabled = readOnly;
    els.incentiveBatchLock.disabled = readOnly;
    els.incentiveRetry.classList.toggle(
      "hidden",
      !incentiveState.detail?.can_retry || incentiveState.saving
    );
    els.incentiveBackToCurrent.classList.toggle(
      "hidden",
      !(
        readOnly &&
        incentiveState.period &&
        incentiveState.detail?.editable &&
        incentiveState.detail?.is_latest_big
      )
    );
    els.exportBtn.disabled = !incentiveState.period;
  }

  function renderIncentiveHistory() {
    const list = incentiveState.detail?.periods || [];
    els.incentiveHistoryCount.textContent = String(list.length);
    els.incentiveHistoryList.replaceChildren();

    if (!list.length) {
      const empty = document.createElement("div");
      empty.className = "points-history-empty";
      empty.textContent = "暂无激励期，保存新的培育小版本后生成。";
      els.incentiveHistoryList.append(empty);
      return;
    }

    for (const period of list) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "points-history-item";
      if (
        incentiveState.period &&
        incentiveState.period.id === period.id
      ) {
        button.classList.add("active");
      }

      const date = document.createElement("span");
      date.className = "points-history-date";
      date.textContent =
        `${period.version_date} · 第 ${period.revision} 次保存`;
      const meta = document.createElement("span");
      meta.className = "points-history-meta";
      meta.textContent =
        `启用 ${period.enabled_count} 个 · ` +
        `测算 ${formatPoints(period.enabled_estimated_total)} · ` +
        `本期 ${formatPoints(period.enabled_current_total)}`;
      button.append(date, meta);
      button.addEventListener("click", () => {
        if (guardPointsDirty(() => viewIncentivePeriod(period.id))) {
          return;
        }
        viewIncentivePeriod(period.id);
      });
      els.incentiveHistoryList.append(button);
    }
  }

  async function viewIncentivePeriod(periodId) {
    setLoading(true);
    try {
      const data = await api(
        `/api/incentive-points/periods/${periodId}`
      );
      if (state.module !== "points" || pointsState.tab !== "incentive") {
        return;
      }
      incentiveState.detail = {
        ...(incentiveState.detail || {}),
        periods: data.periods,
        current_period: data.period,
        entries: data.entries,
        summary: data.summary,
      };
      incentiveState.periods = data.periods || [];
      incentiveState.period = data.period;
      incentiveState.entries = data.entries || [];
      incentiveState.readOnly = true;
      incentiveState.dirty = false;
      incentiveState.selection.clear();
      incentiveState.page = 1;
      els.versionTitle.textContent =
        `激励商品积分 ${data.incentive_version.version_key}`;
      els.versionMeta.textContent =
        `历史激励期 ${data.period.version_date} · ` +
        `第 ${data.period.revision} 次保存 · 只读`;
      els.exportBtn.disabled = false;
      renderIncentiveFilters();
      computeIncentiveFiltered();
      renderIncentiveTable();
      renderIncentiveHistory();
      updateIncentiveSummary();
      updateIncentiveControls();
      renderIncentiveNotice();
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function applyIncentiveBatch(mutator, message) {
    if (incentiveState.readOnly || !incentiveState.selection.size) {
      return;
    }
    for (const entry of incentiveState.entries) {
      if (incentiveState.selection.has(entry.item_id)) {
        mutator(entry);
      }
    }
    incentiveState.dirty = true;
    renderIncentiveTable();
    updateIncentiveSummary();
    updateIncentiveControls();
    toast(message, "success", 2600);
  }

  function askSaveIncentive() {
    if (
      incentiveState.readOnly ||
      incentiveState.saving ||
      !incentiveState.period
    ) {
      return;
    }
    if (!syncIncentiveInputs()) {
      toast("本期积分必须为非负整数，请检查标注单元格", "error", 5000);
      return;
    }
    const invalid = incentiveState.entries.some(
      (entry) =>
        !Number.isInteger(entry.current_points) ||
        entry.current_points < 0
    );
    if (invalid) {
      toast("存在无效的本期积分，请检查后再保存", "error", 5000);
      return;
    }
    const enabled = incentiveState.entries.filter(
      (entry) => entry.is_enabled
    );
    const period = incentiveState.period;
    const text =
      `大版本：${incentiveState.detail.nurture_version.version_key}；` +
      `对应培育期：${period.version_date}；` +
      `激励期：第 ${period.revision} 次保存；` +
      `启用：${enabled.length} 个；` +
      `启用本期积分合计：${formatPoints(
        enabled.reduce(
          (sum, entry) => sum + entry.current_points,
          0
        )
      )}。保存后将覆盖本期并递增修订号。`;
    openConfirm({
      title: "保存激励商品积分",
      text,
      confirmLabel: "确认保存",
      danger: false,
      action: saveIncentive,
    });
  }

  async function saveIncentive() {
    const period = incentiveState.period;
    if (!period || incentiveState.saving) {
      return;
    }
    incentiveState.saving = true;
    updateIncentiveControls();
    setLoading(true);
    try {
      const data = await api(
        `/api/incentive-points/periods/${period.id}/save`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            entries: incentiveState.entries.map((entry) => ({
              item_id: entry.item_id,
              is_enabled: Boolean(entry.is_enabled),
              is_manual: Boolean(entry.is_manual),
              current_points: Number(entry.current_points || 0),
            })),
            base_revision: period.revision,
          }),
        }
      );
      if (state.module !== "points") {
        return;
      }
      applyIncentiveDetail(data);
      toast(
        `已保存 ${data.current_period.version_date} 激励期` +
          `（第 ${data.current_period.revision} 次保存）`,
        "success",
        4200
      );
    } catch (error) {
      toast(error.message, "error", 6000);
      if (error.message.includes("刷新")) {
        await loadIncentiveVersionData(pointsState.activeVersionId);
      }
    } finally {
      incentiveState.saving = false;
      setLoading(false);
      updateIncentiveControls();
    }
  }

  async function retryIncentive() {
    if (!pointsState.activeVersionId) {
      return;
    }
    setLoading(true);
    try {
      const data = await api(
        `/api/product-points/versions/${pointsState.activeVersionId}/incentive/ensure`,
        { method: "POST" }
      );
      if (state.module !== "points") {
        return;
      }
      applyIncentiveDetail(data);
      toast("激励期已生成", "success", 3600);
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setLoading(false);
    }
  }

  function incentiveExportUrl() {
    if (!incentiveState.period) {
      return "";
    }
    return `/api/incentive-points/periods/${incentiveState.period.id}/export`;
  }

  // ---------- events ----------

  function bindEvents() {
    for (const button of els.moduleButtons) {
      button.addEventListener("click", () => {
        if (uploading || settingsState.saving) {
          return;
        }
        const target = button.dataset.module;
        if (state.module === "points" && target === "points") {
          return;
        }
        if (settingsState.active && settingsHasUnsavedChanges()) {
          openConfirm({
            title: "放弃未保存的修改？",
            text:
              "当前积分区间方案有未保存的修改，切换模块后将丢失这些修改。",
            confirmLabel: "放弃修改",
            danger: true,
            action: () => {
              exitSettings();
              activateModule(target);
            },
          });
          return;
        }
        if (pointsHasUnsavedChanges()) {
          openConfirm({
            title: "放弃未保存的修改？",
            text:
              "当前商品积分有未保存的修改，切换模块后将丢失这些修改。",
            confirmLabel: "放弃修改",
            danger: true,
            action: () => activateModule(target),
          });
          return;
        }
        activateModule(target);
      });
    }

    els.settingsButton.addEventListener("click", () => {
      if (uploading || settingsState.saving) {
        return;
      }
      enterSettings();
    });

    els.uploadTrigger.addEventListener("click", () => {
      if (state.module === "center") {
        els.centerPipeline.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
      openUploadWizard(state.module);
    });

    els.fileInput.addEventListener("change", () => {
      const file = els.fileInput.files?.[0];
      els.fileInput.value = "";
      handleFileSelected(file);
    });

    for (const eventName of ["dragenter", "dragover"]) {
      els.uploadTrigger.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        els.uploadTrigger.classList.add("is-dragover");
      });
    }

    for (const eventName of ["dragleave", "drop"]) {
      els.uploadTrigger.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
        els.uploadTrigger.classList.remove("is-dragover");
      });
    }

    els.uploadTrigger.addEventListener("drop", (event) => {
      const file = event.dataTransfer?.files?.[0];
      if (state.module === "center") {
        return;
      }
      openUploadWizard(state.module, file);
    });

    window.addEventListener("dragover", (event) => event.preventDefault());
    window.addEventListener("drop", (event) => event.preventDefault());

    let searchTimerId = null;
    els.searchInput.addEventListener("input", () => {
      if (searchTimerId) {
        clearTimeout(searchTimerId);
      }
      searchTimerId = setTimeout(() => {
        state.filters.search = els.searchInput.value.trim();
        state.page = 1;
        refreshRecordsOnly();
      }, 260);
    });

    els.resetFilters.addEventListener("click", () => resetFilters(true));

    els.prevPage.addEventListener("click", () => {
      if (state.page > 1) {
        state.page -= 1;
        refreshRecordsOnly();
      }
    });

    els.nextPage.addEventListener("click", () => {
      if (state.page * state.pageSize < state.total) {
        state.page += 1;
        refreshRecordsOnly();
      }
    });

    els.exportBtn.addEventListener("click", () => {
      if (state.module === "points") {
        const url =
          pointsState.tab === "incentive"
            ? incentiveExportUrl()
            : pointsExportUrl();
        if (!url) {
          return;
        }
        window.location.href = url;
        toast("正在生成 Excel 文件…", "success", 2600);
        return;
      }
      if (!state.activeVersionId) {
        return;
      }
      window.location.href = config().exportEndpoint(state.activeVersionId);
      toast("正在生成 Excel 文件…", "success", 2600);
    });

    els.drawerClose.addEventListener("click", closeDrawer);
    els.drawerOverlay.addEventListener("click", (event) => {
      if (event.target === els.drawerOverlay) {
        closeDrawer();
      }
    });

    els.confirmCancel.addEventListener("click", closeConfirm);
    els.confirmOverlay.addEventListener("click", (event) => {
      if (event.target === els.confirmOverlay) {
        closeConfirm();
      }
    });
    els.confirmDelete.addEventListener("click", handleConfirm);

    els.dateCancel.addEventListener("click", closeDateModal);
    els.dateOverlay.addEventListener("click", (event) => {
      if (event.target === els.dateOverlay) {
        closeDateModal();
      }
    });
    els.dateConfirm.addEventListener("click", confirmDateUpload);

    els.monthCancel.addEventListener("click", closeMonthModal);
    els.monthOverlay.addEventListener("click", (event) => {
      if (event.target === els.monthOverlay) {
        closeMonthModal();
      }
    });
    els.monthConfirm.addEventListener("click", confirmMonthUpload);

    els.centerNewMonth.addEventListener("click", () =>
      openCycleModal("month")
    );
    els.centerNewWeek.addEventListener("click", () =>
      openCycleModal("week")
    );
    els.centerMonthSelect.addEventListener("change", () => {
      loadCenter(Number(els.centerMonthSelect.value) || null, null);
    });
    els.centerWeekSelect.addEventListener("change", () => {
      loadCenter(
        Number(els.centerMonthSelect.value) || null,
        Number(els.centerWeekSelect.value) || null
      );
    });
    els.centerDeleteWeek.addEventListener("click", () => {
      const week = centerState.overview?.week_cycle;
      if (week) {
        askDeleteCenterCycle(week);
      }
    });

    els.cycleCancel.addEventListener("click", closeCycleModal);
    els.cycleOverlay.addEventListener("click", (event) => {
      if (event.target === els.cycleOverlay) {
        closeCycleModal();
      }
    });
    els.cycleConfirm.addEventListener("click", confirmCycle);
    els.cycleStart.addEventListener("change", () => {
      if (els.cycleStart.value) {
        els.cycleEnd.value = addDays(els.cycleStart.value, 6);
      }
    });

    els.wizardCancel.addEventListener("click", closeUploadWizard);
    els.wizardOverlay.addEventListener("click", (event) => {
      if (event.target === els.wizardOverlay) {
        closeUploadWizard();
      }
    });
    els.wizardConfirm.addEventListener("click", submitWizardUpload);
    els.wizardFile.addEventListener("change", () => {
      const file = els.wizardFile.files?.[0] || null;
      wizardState.file = file;
      els.wizardFileName.textContent = file ? file.name : "点击选择文件";
      updateWizardConfirm();
    });
    els.wizardMonth.addEventListener("change", () => {
      fillWizardWeeks();
      renderWizardExtra();
      refreshWizardDeps();
    });
    els.wizardWeek.addEventListener("change", () => {
      renderWizardExtra();
      refreshWizardDeps();
    });

    els.pointRangeSave.addEventListener("click", askSavePointRanges);
    els.pointRangeReset.addEventListener("click", resetPointRanges);
    els.pointRangeAdd.addEventListener("click", addPointRange);
    els.pointRangeNewValue.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addPointRange();
      }
    });

    els.pointsSearch.addEventListener("input", () => {
      if (pointsSearchTimer) {
        clearTimeout(pointsSearchTimer);
      }
      pointsSearchTimer = setTimeout(() => {
        pointsState.filters.search = els.pointsSearch.value.trim();
        pointsFiltersChanged();
      }, 260);
    });

    els.pointsCycleSelect.addEventListener("change", () => {
      const week = pointsState.weekCycles.find(
        (item) => String(item.id) === els.pointsCycleSelect.value
      );
      if (!week) {
        return;
      }
      if (pointsState.dirty) {
        const previous = pointsState.cycleId;
        els.pointsCycleSelect.value = previous ? String(previous) : "";
        openConfirm({
          title: "切换保存周期？",
          text: "当前本期积分有未保存的修改，切换周期将丢失这些修改。",
          confirmLabel: "切换周期",
          danger: true,
          action: () => switchPointsCycle(week),
        });
        return;
      }
      switchPointsCycle(week);
    });

    els.pointsInversionFilter.addEventListener("change", () => {
      pointsState.filters.inversion =
        els.pointsInversionFilter.checked;
      pointsFiltersChanged();
    });

    els.pointsResetFilters.addEventListener("click", () => {
      pointsState.filters = {
        search: "",
        manufacturer: "",
        price_class: "",
        price_subclass: "",
        inversion: false,
      };
      pointsState.selection.clear();
      pointsState.page = 1;
      renderPointsFilters();
      computePointsFiltered();
      renderPointsTable();
      updatePointsSummary();
      updatePointsControls();
    });

    els.pointsPrevPage.addEventListener("click", () => {
      if (pointsState.page > 1) {
        pointsState.page -= 1;
        renderPointsTable();
      }
    });

    els.pointsNextPage.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(
          pointsState.filtered.length / pointsState.pageSize
        )
      );
      if (pointsState.page < totalPages) {
        pointsState.page += 1;
        renderPointsTable();
      }
    });

    els.pointsSave.addEventListener("click", askSavePoints);
    els.pointsBatchEnable.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_enabled = true;
      }, "已批量启用所选商品");
    });
    els.pointsBatchDisable.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_enabled = false;
      }, "已批量停用所选商品");
    });
    els.pointsBatchManual.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_manual = true;
        entry.estimated_points = entry.loss_based_points;
        entry.current_points = entry.estimated_points;
      }, "已批量改为人工赋分");
    });
    els.pointsBatchClass.addEventListener("click", () => {
      applyPointsBatch((entry) => {
        entry.is_manual = false;
        entry.estimated_points = entry.class_points;
        entry.current_points = entry.estimated_points;
      }, "已批量改为价类赋分");
    });
    els.pointsBatchClear.addEventListener("click", () => {
      pointsState.selection.clear();
      renderPointsTable();
      updatePointsControls();
    });
    els.pointsBackToDraft.addEventListener("click", () => {
      selectPointsVersion(pointsState.activeVersionId, {
        force: true,
      });
    });

    els.pointsTabNurture.addEventListener("click", () => {
      switchPointsTab("nurture");
    });
    els.pointsTabIncentive.addEventListener("click", () => {
      switchPointsTab("incentive");
    });

    els.incentiveSearch.addEventListener("input", () => {
      if (incentiveSearchTimer) {
        clearTimeout(incentiveSearchTimer);
      }
      incentiveSearchTimer = setTimeout(() => {
        incentiveState.filters.search =
          els.incentiveSearch.value.trim();
        incentiveFiltersChanged();
      }, 260);
    });

    els.incentivePositiveFilter.addEventListener("change", () => {
      incentiveState.filters.positiveOnly =
        els.incentivePositiveFilter.checked;
      incentiveFiltersChanged();
    });

    els.incentiveResetFilters.addEventListener("click", () => {
      incentiveState.filters = {
        search: "",
        manufacturer: "",
        price_class: "",
        price_subclass: "",
        positiveOnly: false,
      };
      incentiveState.selection.clear();
      incentiveState.page = 1;
      renderIncentiveFilters();
      computeIncentiveFiltered();
      renderIncentiveTable();
      updateIncentiveSummary();
      updateIncentiveControls();
    });

    els.incentivePrevPage.addEventListener("click", () => {
      if (incentiveState.page > 1) {
        incentiveState.page -= 1;
        renderIncentiveTable();
      }
    });

    els.incentiveNextPage.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(
          incentiveState.filtered.length / incentiveState.pageSize
        )
      );
      if (incentiveState.page < totalPages) {
        incentiveState.page += 1;
        renderIncentiveTable();
      }
    });

    els.incentiveSave.addEventListener("click", askSaveIncentive);
    els.incentiveRetry.addEventListener("click", retryIncentive);
    els.incentiveBatchEnable.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_enabled = true;
      }, "已批量启用所选激励商品");
    });
    els.incentiveBatchDisable.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_enabled = false;
      }, "已批量停用所选激励商品");
    });
    els.incentiveBatchManual.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_manual = true;
        entry.current_points = entry.estimated_points;
      }, "已批量允许人工赋分");
    });
    els.incentiveBatchLock.addEventListener("click", () => {
      applyIncentiveBatch((entry) => {
        entry.is_manual = false;
        entry.current_points = entry.estimated_points;
      }, "已批量锁定为测算积分");
    });
    els.incentiveBatchClear.addEventListener("click", () => {
      incentiveState.selection.clear();
      renderIncentiveTable();
      updateIncentiveControls();
    });
    els.incentiveBackToCurrent.addEventListener("click", () => {
      loadIncentiveVersionData(pointsState.activeVersionId);
    });

    window.addEventListener("beforeunload", (event) => {
      if (
        settingsHasUnsavedChanges() ||
        pointsHasUnsavedChanges()
      ) {
        event.preventDefault();
        event.returnValue = "";
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") {
        return;
      }
      if (!els.monthOverlay.classList.contains("hidden")) {
        closeMonthModal();
      } else if (!els.dateOverlay.classList.contains("hidden")) {
        closeDateModal();
      } else if (!els.confirmOverlay.classList.contains("hidden")) {
        closeConfirm();
      } else if (!els.drawerOverlay.classList.contains("hidden")) {
        closeDrawer();
      }
    });
  }

  async function init() {
    state.filters = defaultFilters();
    bindEvents();
    await activateCenter();
  }

  init();
})();

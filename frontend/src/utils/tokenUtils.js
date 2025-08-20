/**
 * Utility functions for token formatting and display
 */

/**
 * Format token count for display with appropriate abbreviations
 * @param {number} tokenCount - The token count to format
 * @returns {string} Formatted token count string
 */
export const formatTokenCount = (tokenCount) => {
    if (!tokenCount || tokenCount === 0) {
        return '0';
    }

    if (tokenCount < 1000) {
        return tokenCount.toString();
    }

    if (tokenCount < 1000000) {
        const thousands = (tokenCount / 1000).toFixed(1);
        return thousands.endsWith('.0') ? `${Math.floor(tokenCount / 1000)}K` : `${thousands}K`;
    }

    const millions = (tokenCount / 1000000).toFixed(1);
    return millions.endsWith('.0') ? `${Math.floor(tokenCount / 1000000)}M` : `${millions}M`;
};

/**
 * Get token count display with icon for conversation headers
 * @param {number} tokenCount - The token count
 * @returns {object} Object with display text and tooltip
 */
export const getTokenDisplay = (tokenCount) => {
    const formattedCount = formatTokenCount(tokenCount);
    const tooltip = `Total tokens used: ${tokenCount?.toLocaleString() || 0}`;

    return {
        display: formattedCount,
        tooltip
    };
};

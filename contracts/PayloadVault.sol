// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title PayloadVault
/// @notice Stores a base64-encoded payload on BSC testnet (EtherHiding-style reference store).
contract PayloadVault {
    string private _payload;

    event PayloadUpdated(string payload);

    constructor(string memory initialPayload) {
        _payload = initialPayload;
    }

    /// @notice Returns the stored base64 payload via eth_call.
    function get() external view returns (string memory) {
        return _payload;
    }

    /// @notice Replace payload (ownerless demo contract; do not store secrets).
    function set(string memory newPayload) external {
        _payload = newPayload;
        emit PayloadUpdated(newPayload);
    }
}

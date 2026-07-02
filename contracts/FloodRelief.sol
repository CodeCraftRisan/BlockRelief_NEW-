// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * ============================================================
 *   Block-Relief : FloodRelief Smart Contract (Final v3)
 * ============================================================
 *
 *  FIXES vs v2 (Slither report dated 2026):
 *
 *   [PROJECT FLOW]  Admin-controlled payout model:
 *                   finalizeDistribution() now sends each verified
 *                   victim's allocatedAmount directly to the registered
 *                   wallet and emits FundReleased for backend receipt/SMS.
 *                   Victims do NOT request funds themselves.
 *
 *   [HIGH-1 FIXED]  Reentrancy in distribution functions:
 *                   noReentrant guard is applied to ETH-sending functions.
 *                   Failed victim payment reverts the whole distribution,
 *                   so no victim is falsely marked as paid.
 *
 *   [LOW FIXED]     pragma ^0.8.19 → ^0.8.20 (no known severe bugs)
 *
 *   [LOW FIXED]     admin declared immutable
 *
 *   [INFO]          reserve pool logic preserves excess donations.
 *
 *   [INFO]          calls-loop: intentional admin distribution design.
 *                   If any payment fails, the transaction reverts and
 *                   accounting remains consistent.
 *
 *   [INFO]          donorIndex == 0: intentional 1-based mapping.
 *
 *   [INFO]          low-level-calls: .call{} preferred over
 *                   .transfer() to avoid 2300 gas stipend issues.
 *
 *   [SYNTAX FIXED]  distributeBatch(): missing for-loop declaration,
 *                   undeclared batchPaid variable, and resulting
 *                   brace/scope errors — all 6 errors corrected.
 *
 * ============================================================
 */
contract FloodRelief {

    // ============================================================
    //  SECTION 1 : STATE VARIABLES
    // ============================================================

    // [FIX-LOW] immutable — set once in constructor, never changes
    address public immutable admin;

    uint256 public targetFund;
    uint256 public totalDonated;
    uint256 public victimCount;
    bool    public isDistributed;
    bool    private locked;

    // Batch distribution tracking
    uint256 public victimPool;
    uint256 public reservePool;
    uint256 public totalDistributed;
    bool    public distributionFinalized;

    // ============================================================
    //  SECTION 2 : STRUCTS
    // ============================================================

    struct Victim {
        uint256 id;
        bytes32 identityHash;   // SHA-256(NID+name+salt) off-chain, stored as bytes32
        uint256 score;          // Fuzzy AHP score × 100  (e.g. 88.10 → 8810)
        uint256 allocatedAmount; // [FIX-RESEARCH] Stored off-chain allocation in wei
        uint256 reliefAmount;   // wei paid to this victim
        address walletAddress;
        bool    isRegistered;
        bool    isPaid;
    }

    struct Donor {
        address donorAddress;
        uint256 totalAmount;
        uint256 ticketNumber;
        uint256 donatedAt;
    }

    // ============================================================
    //  SECTION 3 : MAPPINGS & ARRAYS
    // ============================================================

    mapping(uint256 => Victim) public victims;
    mapping(address => uint256) public donorIndex;  // 1-based; 0 = not registered
    mapping(bytes32 => bool)    public registeredIdentity; // [FIX-HIGH] Duplicate protection
    mapping(bytes32 => bool)    public recordedDonation;   // Simulated donation reference protection
    Donor[]        public donors;

    // ============================================================
    //  SECTION 4 : EVENTS
    // ============================================================

    event DonationReceived(address indexed donor, uint256 amount, uint256 ticketNumber, uint256 totalDonated);
    event SimulatedDonationReceived(bytes32 indexed donationIdHash, uint256 amountBDT, uint256 amountWei, uint8 paymentMethod, uint256 ticketNumber, uint256 totalDonated);
    event VictimRegistered(uint256 indexed victimId, bytes32 identityHash, uint256 score, uint256 allocatedAmount, address wallet);
    event FundReleased(uint256 indexed victimId, uint256 amount, address wallet);
    event DistributionFinalized(uint256 victimPool, uint256 reservePool);
    event ReserveWithdrawn(address indexed receiver, uint256 amount);
    event TargetFundUpdated(uint256 newTarget);

    // ============================================================
    //  SECTION 5 : MODIFIERS
    // ============================================================

    modifier onlyAdmin() {
        require(msg.sender == admin, "Only admin");
        _;
    }

    modifier noReentrant() {
        require(!locked, "Reentrancy blocked");
        locked = true;
        _;
        locked = false;
    }

    // ============================================================
    //  SECTION 6 : CONSTRUCTOR
    // ============================================================

    constructor(uint256 targetFundInWei) {
        admin      = msg.sender;
        targetFund = targetFundInWei;
    }

    // ============================================================
    //  SECTION 7 : ADMIN FUNCTIONS
    // ============================================================

    function registerVictim(
        bytes32 identityHash,
        uint256 score,
        uint256 allocatedAmount,
        address wallet
    ) external onlyAdmin {
        require(!isDistributed,               "Distribution already done");
        require(score > 0,                    "Score must be > 0");
        require(wallet != address(0),         "Invalid wallet");
        require(!registeredIdentity[identityHash], "Duplicate victim");

        registeredIdentity[identityHash] = true;
        victimCount += 1;
        victims[victimCount] = Victim({
            id:              victimCount,
            identityHash:    identityHash,
            score:           score,
            allocatedAmount: allocatedAmount,
            reliefAmount:    0,
            walletAddress:   wallet,
            isRegistered:    true,
            isPaid:          false
        });

        emit VictimRegistered(victimCount, identityHash, score, allocatedAmount, wallet);
    }

    function updateTargetFund(uint256 newTargetInWei) external onlyAdmin {
        require(!isDistributed, "Already distributed");
        targetFund = newTargetInWei;
        emit TargetFundUpdated(newTargetInWei);
    }

    // ============================================================
    //  SECTION 8 : DONATE
    // ============================================================

    function _recordDonation(address donor, uint256 amount) internal returns (uint256 ticket) {
        require(amount > 0,      "Donation must be > 0");
        require(!isDistributed,  "Distribution already done");

        totalDonated += amount;

        if (donorIndex[donor] == 0) {
            // [INFO] donorIndex == 0 check is intentional (1-based mapping)
            donors.push(Donor({
                donorAddress: donor,
                totalAmount:  amount,
                ticketNumber: donors.length + 1,
                donatedAt:    block.timestamp
            }));
            donorIndex[donor] = donors.length;
            ticket = donors.length;
        } else {
            uint256 idx = donorIndex[donor] - 1;
            donors[idx].totalAmount += amount;
            donors[idx].donatedAt   = block.timestamp;
            ticket = donors[idx].ticketNumber;
        }

        emit DonationReceived(donor, amount, ticket, totalDonated);
    }

    function donate() public payable {
        _recordDonation(msg.sender, msg.value);
    }

    /**
     * Non-wallet donor donation record.
     * Backend payment simulator sends equivalent native coin/ETH to this function
     * and stores only the hash of the Donation Tracking ID on-chain.
     * paymentMethod codes are handled by backend/frontend:
     * 1=bKash Simulation, 2=Nagad Simulation, 3=Rocket Simulation,
     * 4=Bank/Card Simulation.
     */
    function donateWithReference(
        bytes32 donationIdHash,
        uint256 amountBDT,
        uint8 paymentMethod
    ) external payable returns (uint256 ticket) {
        require(donationIdHash != bytes32(0), "Invalid donation ref");
        require(!recordedDonation[donationIdHash], "Donation ref already used");
        require(amountBDT > 0, "Amount BDT must be > 0");
        require(paymentMethod >= 1 && paymentMethod <= 4, "Invalid payment method");

        recordedDonation[donationIdHash] = true;
        ticket = _recordDonation(msg.sender, msg.value);

        emit SimulatedDonationReceived(
            donationIdHash,
            amountBDT,
            msg.value,
            paymentMethod,
            ticket,
            totalDonated
        );
    }

    receive() external payable {
        donate();
    }

    // ============================================================
    //  SECTION 9 : ADMIN-CONTROLLED DISTRIBUTION
    // ============================================================

    /**
     * Admin finalizes distribution and sends each victim's allocatedAmount
     * directly to the registered wallet. This matches the project flow:
     * donor -> contract -> admin distribution -> victim account/wallet.
     *
     * FundReleased is emitted for every successful victim payment so the
     * backend event listener can credit the bank/MFS simulator, generate
     * receipts, and send SMS notifications.
     */
    function finalizeDistribution() external onlyAdmin noReentrant {
        require(totalDonated >= targetFund, "Target fund not reached");
        require(!isDistributed,             "Already finalized");
        require(victimCount > 0,            "No victims registered");

        uint256 bal = address(this).balance;
        uint256 initialReserve = bal > targetFund ? bal - targetFund : 0;
        uint256 availableForVictims = bal - initialReserve;
        uint256 totalAllocated = 0;
        uint256 batchPaid = 0;

        for (uint256 i = 1; i <= victimCount; i++) {
            Victim storage v0 = victims[i];
            require(v0.isRegistered, "Victim not registered");
            require(!v0.isPaid,      "Already paid");
            require(v0.allocatedAmount > 0, "No relief allocated");
            totalAllocated += v0.allocatedAmount;
        }
        require(totalAllocated > 0, "No relief allocated");

        bool scaleDown = totalAllocated > availableForVictims;

        isDistributed = true;
        distributionFinalized = true;

        for (uint256 i = 1; i <= victimCount; i++) {
            Victim storage v = victims[i];

            uint256 amount;
            if (scaleDown) {
                // If the admin set a smaller test target than the full off-chain allocation,
                // distribute the available victim pool proportionally instead of reverting.
                amount = (i == victimCount)
                    ? (availableForVictims - batchPaid)
                    : (availableForVictims * v.allocatedAmount) / totalAllocated;
            } else {
                amount = v.allocatedAmount;
            }
            require(amount > 0, "Calculated payment is zero");

            batchPaid += amount;
            require(batchPaid <= availableForVictims, "Insufficient victim pool");

            v.isPaid = true;
            v.reliefAmount = amount;
            totalDistributed += amount;

            (bool ok, ) = payable(v.walletAddress).call{value: amount}("");
            require(ok, "Payment failed");

            emit FundReleased(i, amount, v.walletAddress);
        }

        victimPool = batchPaid;
        reservePool = initialReserve + (availableForVictims - batchPaid);

        emit DistributionFinalized(victimPool, reservePool);
    }

    // ============================================================
    //  SECTION 11 : RESERVE WITHDRAWAL
    // ============================================================

    function withdrawReserve(address payable receiver) external onlyAdmin noReentrant {
        require(reservePool > 0, "No reserve funds");
        require(receiver != address(0), "Invalid receiver");

        uint256 amount = reservePool;
        reservePool = 0;

        (bool ok, ) = receiver.call{value: amount}("");
        require(ok, "Reserve transfer failed");

        emit ReserveWithdrawn(receiver, amount);
    }

    // ============================================================
    //  SECTION 12 : VIEW FUNCTIONS
    // ============================================================

    function getContractBalance() external view returns (uint256) {
        return address(this).balance;
    }

    function getReserveBalance() external view returns (uint256) {
        return reservePool;
    }

    function getDonorCount() external view returns (uint256) {
        return donors.length;
    }

    function getDonor(uint256 index) external view returns (
        address donorAddress,
        uint256 totalAmount,
        uint256 ticketNumber,
        uint256 donatedAt
    ) {
        require(index < donors.length, "Invalid donor index");
        Donor memory d = donors[index];
        return (d.donorAddress, d.totalAmount, d.ticketNumber, d.donatedAt);
    }

    function getMyTicket() external view returns (uint256) {
        uint256 idx = donorIndex[msg.sender];
        if (idx == 0) return 0;
        return donors[idx - 1].ticketNumber;
    }

    function getVictim(uint256 id) external view returns (
        uint256  vid,
        bytes32  identityHash,
        uint256  score,
        uint256  allocatedAmount,
        uint256  reliefAmount,
        address  wallet,
        bool     isPaid
    ) {
        require(id > 0 && id <= victimCount, "Invalid victim id");
        Victim memory v = victims[id];
        return (v.id, v.identityHash, v.score, v.allocatedAmount, v.reliefAmount, v.walletAddress, v.isPaid);
    }

    function getFundProgress() external view returns (
        uint256 collected,
        uint256 target,
        uint256 percent
    ) {
        uint256 pct = targetFund == 0 ? 0 : (totalDonated * 100) / targetFund;
        return (totalDonated, targetFund, pct);
    }

    function getDistributionProgress() external view returns (
        uint256 totalVictims,
        uint256 weiDistributed,
        bool    isFinalized
    ) {
        return (victimCount, totalDistributed, isDistributed);
    }

    function isAdmin(address user) external view returns (bool) {
        return user == admin;
    }
}
